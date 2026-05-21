# 企业资料处理 Copilot MVP

一个能在 24 小时内做完、面试官 10 分钟内可以验证的企业资料处理助手。
功能：**文档摄入 → 向量检索 → LLM 问答（带引用） → 结构化摘要**。

支持入口：Web UI、REST API、命令行。

---

## 1. 架构

```
                  ┌─────────────┐
   PDF/TXT/MD ──> │  ingest.py  │ ─切块─> ┌─────────────┐
                  └─────────────┘         │   store.py  │
                                          │ bge-small-zh│
                                          │ + numpy 余弦│
                                          └──────┬──────┘
                                                 │ Top-K
                                                 ▼
   用户问题  ─────────────────────────────> ┌─────────────┐
                                          │    qa.py    │ ─> 答案 + 引用 [n]
                                          │ prompt 拼装 │
                                          └──────┬──────┘
                                                 │
                                                 ▼
                                          ┌─────────────┐
                                          │   llm.py    │ DeepSeek/OpenAI 兼容
                                          └─────────────┘
```

技术栈：
- **后端**：FastAPI + uvicorn（自带 Swagger UI 当作 API 验证入口）
- **检索后端（可切换）**：
  - 默认 **TF-IDF**（scikit-learn，`char_wb` 2-3 gram）—— 零外部模型、首启即可用
  - 可选 **bge-small-zh-v1.5** 向量化（联网下载 ~100 MB），通过 `EMBEDDING_BACKEND=embed` 启用
  - 两个 backend 同一接口，调用方不感知差异 — 见 [debug_log.md](docs/debug_log.md#问题-2) 决策背景
- **LLM**：DeepSeek `deepseek-chat`（OpenAI 兼容协议，换 Qwen/Kimi 改 `.env` 即可）
- **存储**：JSON + pickle/npz 文件，无 DB 依赖

---

## 2. 启动方式（10 分钟内验证）

### 2.1 准备环境

```powershell
# 1. 进入项目目录
cd C:\Users\A\copilot-mvp

# 2. 激活虚拟环境（已建好）
.\.venv\Scripts\Activate.ps1

# 3. 配置 LLM key
copy .env.example .env
# 然后编辑 .env，填入 DeepSeek key
```

### 2.2 命令行验证（无 key 也可以跑检索）

```powershell
# 摄入 3 份示例资料
python scripts\cli.py ingest data\samples\travel_policy.md
python scripts\cli.py ingest data\samples\q1_report.md
python scripts\cli.py ingest data\samples\meeting_minutes.md

# 列出
python scripts\cli.py list

# 只做检索（不调 LLM，验证向量库）
python scripts\cli.py search "差旅费报销标准"

# 问答（需要 LLM key）
python scripts\cli.py qa "差旅费报销有哪些标准？"

# 结构化摘要（需要 LLM key）
python scripts\cli.py summary <doc_id>
```

### 2.3 Web / API 验证

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Web UI：<http://127.0.0.1:8000/>
- Swagger UI：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/api/health>

### 接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查 + 已索引文档数 |
| POST | `/api/upload` | 上传文档（multipart/form-data） |
| GET | `/api/docs` | 列出所有已索引文档 |
| POST | `/api/retrieve` | **只做检索不调 LLM**，可离线验证 |
| POST | `/api/qa` | 问答（检索 + LLM + 引用） |
| POST | `/api/summary` | 结构化摘要（LLM） |

---

## 3. 关键文件说明

| 文件 | 作用 |
|---|---|
| `app/config.py` | Pydantic Settings，所有环境变量集中管理 |
| `app/ingest.py` | PDF/TXT/MD 解析 + 滑窗切块（带偏移） |
| `app/store.py` | `DocStore`：本地向量库（meta.json + .npy 文件），支持 `add` / `search` |
| `app/llm.py` | LLM 调用封装，记录 token 用量 |
| `app/qa.py` | RAG 问答：检索 → 拼 prompt → 调 LLM → 输出答案 + 引用结构 |
| `app/summary.py` | 结构化摘要，prompt 约束 JSON schema + 正则兜底解析 |
| `app/main.py` | FastAPI 路由：`/api/upload` `/api/docs` `/api/qa` `/api/summary` |
| `scripts/cli.py` | 命令行入口，子命令 `ingest/list/search/qa/summary` |
| `web/index.html` | 单文件前端 |
| `tests/test_ingest.py` | 切块单元测试 |
| `tests/test_qa_mock.py` | Mock LLM 的端到端测试 |

---

## 4. 测试

```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```

测试项：
- 切块逻辑（基础切分、短文本、空文本）
- 端到端：mock LLM，验证检索 → 引用结构齐全

---

## 5. 日志

- `logs/app.log`：API 请求 + LLM 调用 + token 用量
- 启动后 `Get-Content logs\app.log -Wait` 可实时查看

---

## 6. 其他文档

- [AI 协作说明](docs/ai_collaboration.md) — 用了哪些 AI 工具，怎么用的，哪些没用
- [排错记录](docs/debug_log.md) — 一条真实排错过程
