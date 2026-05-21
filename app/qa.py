from .llm import chat
from .store import DocStore

QA_PROMPT = """你是企业资料分析助手。仅根据下列资料片段回答用户问题。

资料片段（编号 [n]）：
{context}

用户问题：{question}

回答要求：
1. 仅使用资料中的信息。资料未涵盖时，明确回答"资料中未提及"，不要编造。
2. 引用具体信息时，用 [n] 标注片段编号，允许多个，例如 [1][3]。
3. 简明、结构化，必要时分点。
"""


def answer(store: DocStore, question: str, top_k: int = 5) -> dict:
    hits = store.search(question, top_k=top_k)
    if not hits:
        return {"answer": "知识库为空，请先上传资料。", "citations": []}

    context = "\n\n".join(
        f"[{i+1}] (来源: {h['filename']}, 片段 #{h['chunk']['idx']})\n{h['chunk']['text']}"
        for i, h in enumerate(hits)
    )
    prompt = QA_PROMPT.format(context=context, question=question)
    reply = chat([{"role": "user", "content": prompt}])

    return {
        "answer": reply,
        "citations": [
            {
                "id": i + 1,
                "doc_id": h["doc_id"],
                "filename": h["filename"],
                "chunk_idx": h["chunk"]["idx"],
                "offset": [h["chunk"]["start"], h["chunk"]["end"]],
                "score": round(h["score"], 4),
                "preview": h["chunk"]["text"][:200],
            }
            for i, h in enumerate(hits)
        ],
    }
