from pathlib import Path

from pypdf import PdfReader


def load_document(path: str) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(p))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if suffix in (".txt", ".md"):
        return p.read_text(encoding="utf-8")
    raise ValueError(f"unsupported file type: {suffix}")


def chunk_text(text: str, size: int = 500, overlap: int = 50) -> list[dict]:
    """按字符滑窗切块，保留起止偏移便于回溯定位。"""
    chunks: list[dict] = []
    text = text.strip()
    start, idx = 0, 0
    while start < len(text):
        end = min(start + size, len(text))
        body = text[start:end].strip()
        if body:
            chunks.append({"idx": idx, "text": body, "start": start, "end": end})
            idx += 1
        if end >= len(text):
            break
        start = end - overlap
    return chunks
