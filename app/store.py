"""文档向量库。

设计选择：
- 默认走 TF-IDF（scikit-learn）—— 零外部模型下载，首启即可用，适合 MVP 演示与
  无 GPU 的部署场景。
- 可选切到 sentence-transformers 向量化（如 BAAI/bge-small-zh-v1.5），通过
  `EMBEDDING_BACKEND=embed` 启用，需联网首次下载约 100 MB 模型。

两种 backend 暴露同一个接口 (add / search)，调用方不感知差异。
"""
import json
import logging
import pickle
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

log = logging.getLogger("copilot.store")


class TfidfBackend:
    name = "tfidf"

    def __init__(self):
        # 中文按字符 2-gram 切，无需外部分词器
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3))
        self._all_texts: list[str] = []
        self._owner: list[tuple[str, int]] = []  # (doc_id, chunk_idx_in_doc)
        self._matrix = None  # sparse

    def fit_add(self, doc_id: str, texts: list[str]) -> None:
        start = len(self._all_texts)
        self._all_texts.extend(texts)
        self._owner.extend([(doc_id, i) for i in range(len(texts))])
        # 简单实现：每次新增重新 fit；MVP 体量没问题
        self._matrix = self.vectorizer.fit_transform(self._all_texts)
        log.info("tfidf refit: total=%d new=%d", len(self._all_texts), len(texts))

    def search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        if self._matrix is None or self._matrix.shape[0] == 0:
            return []
        q_vec = self.vectorizer.transform([query])
        # cosine 相似度（TfidfVectorizer 默认 l2 归一化）= 点积
        scores = (self._matrix @ q_vec.T).toarray().ravel()
        idxs = np.argsort(-scores)[:top_k]
        return [(int(i), float(scores[i])) for i in idxs if scores[i] > 0]

    def owner_of(self, global_idx: int) -> tuple[str, int]:
        return self._owner[global_idx]

    def save(self, path: Path) -> None:
        with open(path, "wb") as f:
            pickle.dump({
                "vectorizer": self.vectorizer,
                "texts": self._all_texts,
                "owner": self._owner,
                "matrix": self._matrix,
            }, f)

    def load(self, path: Path) -> None:
        if not path.exists():
            return
        with open(path, "rb") as f:
            d = pickle.load(f)
        self.vectorizer = d["vectorizer"]
        self._all_texts = d["texts"]
        self._owner = d["owner"]
        self._matrix = d["matrix"]


class EmbedBackend:
    name = "embed"

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)
        self._all_emb: list[np.ndarray] = []
        self._owner: list[tuple[str, int]] = []

    def fit_add(self, doc_id: str, texts: list[str]) -> None:
        emb = self.model.encode(texts, normalize_embeddings=True)
        self._all_emb.append(emb)
        self._owner.extend([(doc_id, i) for i in range(len(texts))])
        log.info("embed add: doc_id=%s new=%d", doc_id, len(texts))

    def _matrix(self):
        return np.vstack(self._all_emb) if self._all_emb else None

    def search(self, query: str, top_k: int) -> list[tuple[int, float]]:
        m = self._matrix()
        if m is None or m.shape[0] == 0:
            return []
        q = self.model.encode([query], normalize_embeddings=True)[0]
        scores = m @ q
        idxs = np.argsort(-scores)[:top_k]
        return [(int(i), float(scores[i])) for i in idxs]

    def owner_of(self, global_idx: int) -> tuple[str, int]:
        return self._owner[global_idx]

    def save(self, path: Path) -> None:
        np.savez(path,
                 emb=self._matrix() if self._all_emb else np.zeros((0, 0)),
                 owner_doc=np.array([o[0] for o in self._owner]),
                 owner_idx=np.array([o[1] for o in self._owner]))

    def load(self, path: Path) -> None:
        npz_path = path.with_suffix(".npz")
        if not npz_path.exists():
            return
        data = np.load(npz_path, allow_pickle=False)
        emb = data["emb"]
        if emb.size > 0:
            self._all_emb = [emb]
        self._owner = list(zip(data["owner_doc"].tolist(), data["owner_idx"].tolist()))


class DocStore:
    """统一对外接口，内部按 backend 名分发。"""

    def __init__(self, store_dir: str, model_name: str, backend: str = "tfidf"):
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.backend_name = backend
        self.backend = TfidfBackend() if backend == "tfidf" else EmbedBackend(model_name)
        self.docs: dict[str, dict] = {}  # doc_id -> {filename, chunks}
        self._load()

    def _meta_path(self) -> Path:
        return self.store_dir / "meta.json"

    def _backend_path(self) -> Path:
        return self.store_dir / f"{self.backend_name}.bin"

    def _load(self) -> None:
        if self._meta_path().exists():
            self.docs = json.loads(self._meta_path().read_text(encoding="utf-8"))
        self.backend.load(self._backend_path())

    def _save(self) -> None:
        self._meta_path().write_text(
            json.dumps(self.docs, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.backend.save(self._backend_path())

    def add(self, doc_id: str, filename: str, chunks: list[dict]) -> None:
        self.docs[doc_id] = {"filename": filename, "chunks": chunks}
        self.backend.fit_add(doc_id, [c["text"] for c in chunks])
        self._save()

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        results = self.backend.search(query, top_k=top_k)
        hits = []
        for global_idx, score in results:
            doc_id, chunk_idx = self.backend.owner_of(global_idx)
            if doc_id not in self.docs:
                continue
            doc = self.docs[doc_id]
            if chunk_idx >= len(doc["chunks"]):
                continue
            hits.append({
                "doc_id": doc_id,
                "filename": doc["filename"],
                "chunk": doc["chunks"][chunk_idx],
                "score": score,
            })
        return hits
