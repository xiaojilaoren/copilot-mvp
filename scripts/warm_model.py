"""预热 embedding 模型到本地 HF 缓存。

国内首次下载经常因为 TLS 握手抖动而失败，这里用 huggingface_hub.snapshot_download
配合重试逻辑把模型完整拉到本地缓存，sentence-transformers 之后从缓存加载就稳了。

用法：python scripts/warm_model.py
"""
import os
import sys
import time

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

from huggingface_hub import snapshot_download  # noqa: E402

MODEL_ID = "BAAI/bge-small-zh-v1.5"
MAX_RETRY = 5

for i in range(1, MAX_RETRY + 1):
    try:
        print(f"[try {i}/{MAX_RETRY}] snapshot_download({MODEL_ID}) ...")
        path = snapshot_download(repo_id=MODEL_ID, endpoint=os.environ["HF_ENDPOINT"])
        print(f"OK -> {path}")
        sys.exit(0)
    except Exception as e:
        print(f"  failed: {type(e).__name__}: {e}")
        if i < MAX_RETRY:
            sleep_s = 2 ** i
            print(f"  retrying after {sleep_s}s ...")
            time.sleep(sleep_s)

print("ALL RETRIES FAILED")
sys.exit(1)
