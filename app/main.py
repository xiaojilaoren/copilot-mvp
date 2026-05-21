import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from openai import APIError, AuthenticationError
from pydantic import BaseModel

from .config import settings
from .ingest import chunk_text, load_document
from .qa import answer
from .store import DocStore
from .summary import summarize

Path("logs").mkdir(exist_ok=True)
Path(settings.data_dir).mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("copilot")

app = FastAPI(title="Enterprise Doc Copilot MVP", version="0.1.0")
store = DocStore(settings.store_dir, settings.embedding_model, backend=settings.embedding_backend)


class QARequest(BaseModel):
    question: str
    top_k: int = 5


class SummaryRequest(BaseModel):
    doc_id: str


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    html_path = Path("web/index.html")
    if not html_path.exists():
        return "<h1>Copilot MVP</h1><p>访问 <a href='/docs'>/docs</a> 查看 API。</p>"
    return html_path.read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "docs": len(store.docs), "model": settings.llm_model}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)) -> dict:
    doc_id = uuid.uuid4().hex[:8]
    save_path = Path(settings.data_dir) / f"{doc_id}_{file.filename}"
    save_path.write_bytes(await file.read())
    log.info("upload doc_id=%s filename=%s bytes=%d",
             doc_id, file.filename, save_path.stat().st_size)

    try:
        text = load_document(str(save_path))
    except ValueError as e:
        raise HTTPException(400, str(e))

    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    log.info("ingest doc_id=%s chars=%d chunks=%d", doc_id, len(text), len(chunks))

    store.add(doc_id, file.filename, chunks)
    return {"doc_id": doc_id, "filename": file.filename, "chunks": len(chunks)}


@app.get("/api/docs")
def list_docs() -> list[dict]:
    return [
        {"doc_id": k, "filename": v["filename"], "chunks": len(v["chunks"])}
        for k, v in store.docs.items()
    ]


@app.post("/api/retrieve")
def retrieve(req: QARequest) -> dict:
    """只做向量检索，不调 LLM。用于离线验证和检索质量调试。"""
    log.info("retrieve question=%r top_k=%d", req.question, req.top_k)
    hits = store.search(req.question, top_k=req.top_k)
    return {
        "question": req.question,
        "backend": store.backend_name,
        "hits": [
            {
                "rank": i + 1,
                "doc_id": h["doc_id"],
                "filename": h["filename"],
                "chunk_idx": h["chunk"]["idx"],
                "score": round(h["score"], 4),
                "preview": h["chunk"]["text"][:200],
            }
            for i, h in enumerate(hits)
        ],
    }


@app.post("/api/qa")
def qa(req: QARequest) -> dict:
    log.info("qa question=%r top_k=%d", req.question, req.top_k)
    try:
        result = answer(store, req.question, top_k=req.top_k)
    except AuthenticationError as e:
        log.warning("LLM auth failed: %s", e)
        raise HTTPException(401, f"LLM 鉴权失败，请检查 .env 中的 LLM_API_KEY：{e.message}")
    except APIError as e:
        log.warning("LLM API error: %s", e)
        raise HTTPException(502, f"LLM 上游异常：{e.message}")
    log.info("qa answered citations=%d", len(result["citations"]))
    return result


@app.post("/api/summary")
def doc_summary(req: SummaryRequest) -> dict:
    if req.doc_id not in store.docs:
        raise HTTPException(404, "doc_id not found")
    doc = store.docs[req.doc_id]
    full_text = "\n".join(c["text"] for c in doc["chunks"])
    log.info("summary doc_id=%s chars=%d", req.doc_id, len(full_text))
    try:
        result = summarize(full_text)
    except AuthenticationError as e:
        raise HTTPException(401, f"LLM 鉴权失败：{e.message}")
    except APIError as e:
        raise HTTPException(502, f"LLM 上游异常：{e.message}")
    return {"doc_id": req.doc_id, "filename": doc["filename"], "summary": result}
