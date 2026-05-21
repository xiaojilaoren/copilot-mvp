"""命令行入口，与 API 共用底层模块。

用法示例：
    python scripts/cli.py ingest data/samples/travel_policy.md
    python scripts/cli.py list
    python scripts/cli.py qa "差旅费报销最高标准是多少？"
    python scripts/cli.py summary <doc_id>
"""
import argparse
import json
import sys
import uuid
from pathlib import Path

# Windows 控制台默认 cp936，强制 UTF-8 防中文乱码
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import settings  # noqa: E402
from app.ingest import chunk_text, load_document  # noqa: E402
from app.qa import answer  # noqa: E402
from app.store import DocStore  # noqa: E402
from app.summary import summarize  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(prog="copilot")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ing = sub.add_parser("ingest", help="摄入文档")
    p_ing.add_argument("path")

    p_qa = sub.add_parser("qa", help="问答")
    p_qa.add_argument("question")
    p_qa.add_argument("--top-k", type=int, default=5)

    p_sum = sub.add_parser("summary", help="结构化摘要")
    p_sum.add_argument("doc_id")

    sub.add_parser("list", help="列出所有文档")

    p_search = sub.add_parser("search", help="只做检索不调 LLM（无 key 也能验证）")
    p_search.add_argument("query")
    p_search.add_argument("--top-k", type=int, default=5)

    args = parser.parse_args()
    store = DocStore(settings.store_dir, settings.embedding_model, backend=settings.embedding_backend)

    if args.cmd == "ingest":
        doc_id = uuid.uuid4().hex[:8]
        text = load_document(args.path)
        chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
        store.add(doc_id, Path(args.path).name, chunks)
        print(f"OK doc_id={doc_id} chunks={len(chunks)}")

    elif args.cmd == "qa":
        print(json.dumps(answer(store, args.question, top_k=args.top_k),
                         ensure_ascii=False, indent=2))

    elif args.cmd == "summary":
        if args.doc_id not in store.docs:
            print(f"doc_id not found: {args.doc_id}")
            sys.exit(1)
        doc = store.docs[args.doc_id]
        text = "\n".join(c["text"] for c in doc["chunks"])
        print(json.dumps(summarize(text), ensure_ascii=False, indent=2))

    elif args.cmd == "list":
        if not store.docs:
            print("(empty)")
        for k, v in store.docs.items():
            print(f"{k}\t{v['filename']}\t{len(v['chunks'])} chunks")

    elif args.cmd == "search":
        hits = store.search(args.query, top_k=args.top_k)
        for h in hits:
            print(f"[{h['score']:.4f}] {h['filename']} #chunk{h['chunk']['idx']}")
            print(f"  {h['chunk']['text'][:140]}")


if __name__ == "__main__":
    main()
