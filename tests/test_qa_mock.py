"""端到端测试：mock LLM，验证检索 → prompt 拼装 → 引用结构 全链路。

跑这个测试不需要 LLM API key，也不需要联网（除了首次下载 embedding 模型）。
"""
from unittest.mock import patch

from app.config import settings
from app.ingest import chunk_text
from app.qa import answer
from app.store import DocStore


def test_qa_returns_citations(tmp_path):
    store = DocStore(str(tmp_path / "store"), settings.embedding_model)
    text = (
        "本公司差旅费报销标准如下：一般员工每日餐费补贴 100 元，住宿费上限 400 元。"
        "高级管理人员每日餐费补贴 200 元，住宿费上限 800 元。"
        "需提供正规发票，电子发票需为 PDF 格式。"
    )
    chunks = chunk_text(text, size=80, overlap=10)
    store.add("test001", "travel.md", chunks)

    with patch("app.qa.chat", return_value="一般员工餐费补贴 100 元 [1]。"):
        result = answer(store, "餐费补贴多少？", top_k=3)

    assert "answer" in result
    assert isinstance(result["citations"], list)
    assert len(result["citations"]) > 0
    # 引用结构字段齐全
    c = result["citations"][0]
    for key in ("id", "doc_id", "filename", "chunk_idx", "offset", "score", "preview"):
        assert key in c
    assert c["filename"] == "travel.md"
