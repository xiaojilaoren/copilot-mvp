"""单元测试：文档切块逻辑（不触发 LLM、不触发模型下载）。"""
from app.ingest import chunk_text


def test_chunk_basic_split():
    text = "A" * 1200
    chunks = chunk_text(text, size=500, overlap=50)
    assert len(chunks) >= 3
    assert chunks[0]["start"] == 0
    assert chunks[0]["end"] == 500
    # 第二块起点应为 size - overlap = 450
    assert chunks[1]["start"] == 450
    # 全部 chunk 都不超过 size
    assert all(len(c["text"]) <= 500 for c in chunks)


def test_chunk_short_text_one_chunk():
    text = "短文本，不应被切分。"
    chunks = chunk_text(text, size=500, overlap=50)
    assert len(chunks) == 1
    assert chunks[0]["text"] == text


def test_chunk_empty_text():
    chunks = chunk_text("   ", size=500, overlap=50)
    assert chunks == []
