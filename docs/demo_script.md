# 3-5 分钟演示脚本（用于录屏）

> 目标：让面试官在 5 分钟内看到完整链路 + 关键工程细节。
> 录屏建议工具：OBS / ScreenToGif（小体积）/ Windows Game Bar (Win+G)。

---

## 镜头 1 (0:00-0:30)：开场与架构

- 屏幕显示：项目根目录树（`tree /F`）。
- 旁白：
  > 这是企业资料处理 Copilot MVP，做的是 RAG：文档摄入、向量检索、LLM 问答带引用、结构化摘要。
  > 后端 FastAPI，向量用 bge-small-zh 中文小模型 + numpy 余弦相似度，没有引入 LangChain 或外部向量库，因为 MVP 体量没必要、可控性也更好。

```powershell
cd C:\Users\A\copilot-mvp
tree /F app data\samples docs
```

---

## 镜头 2 (0:30-1:30)：启动服务 + 看日志

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- 浏览器开两个 tab：<http://127.0.0.1:8000/> 和 <http://127.0.0.1:8000/docs>。
- 旁白：
  > 服务起来后，根路径是简易 UI，/docs 是自动生成的 OpenAPI 文档——这是 FastAPI 的优势，面试时就能直接验证接口。

---

## 镜头 2.5 (1:30-2:00)：只做检索的入口（不依赖 LLM key）

- 命令行运行：
  ```powershell
  python scripts\cli.py search "差旅费报销标准"
  python scripts\cli.py search "ISO 27001 认证"
  python scripts\cli.py search "年终奖政策"
  ```
- 旁白：
  > 项目有 /api/retrieve 端点——只做向量检索不调 LLM。前两个 query 命中了对应文档，第三个全文档分数都很低（资料里没有），这是 RAG 防幻觉的基础——LLM 看到的就是这些 chunk，资料没覆盖时它会回答"未提及"。

## 镜头 3 (2:00-2:30)：上传 + 索引

- 在 Web UI 上传 `data/samples/travel_policy.md`。
- 显示返回：`{"doc_id": "xxxxx", "filename": "travel_policy.md", "chunks": 4}`。
- 切到终端，`Get-Content logs\app.log -Tail 10`，展示一条 ingest 日志。
- 旁白：
  > 上传后端会切块、做 embedding、存到 numpy 文件里。日志里记录了 doc_id、字符数、chunk 数，便于排查。

---

## 镜头 4 (2:30-3:30)：问答 + 引用

- 在 UI 提问："差旅费报销标准是多少？需要哪些发票？"
- 展示返回：答案 + 下方 [1][2] 两个片段卡片（含 doc_id、chunk_idx、score、预览）。
- 旁白：
  > 答案里 [n] 标注对应下方引用片段——这是 RAG 的核心：可追溯。
  > Prompt 里我强制要求 LLM 在资料未涵盖时回答"未提及"，这是控幻觉的关键，不能省。

- 接着提一个**超出资料范围**的问题："公司的年终奖政策是什么？" → LLM 应该回答"资料中未提及"。
- 旁白：
  > 这一条证明 RAG 系统不会胡编——这是面试时最容易被追问的点。

---

## 镜头 5 (3:30-4:30)：结构化摘要 + 命令行入口

- UI 上点结构化摘要，展示返回的 JSON（title、abstract、key_points、entities、action_items）。
- 切到终端：
  ```powershell
  python scripts\cli.py qa "Q2 重点工作有哪些？"
  python scripts\cli.py search "差旅费"
  ```
- 旁白：
  > 同一套底层模块，既是 API 也是 CLI，方便集成到 CI 或脚本里。

---

## 镜头 6 (4:30-5:00)：日志 + 收尾

```powershell
Get-Content logs\app.log -Tail 20
```

- 展示完整链路日志：upload → ingest → qa → llm.chat (含 token usage) → 引用数。
- 旁白：
  > 每一步都有日志，token 用量也打了。下一步会接 SQLite 做持久化、加权限、引入更细的引用回溯（PDF 页码级）。

---

## 录屏前 checklist

- [ ] `.env` 已配 DeepSeek key
- [ ] 删空 `data/store/` 让索引演示更直观（`Remove-Item data\store\* -Recurse`）
- [ ] 清空 `logs/app.log`（`Clear-Content logs\app.log`）
- [ ] 浏览器开好两个 tab，提前预热（避免录屏中等加载）
- [ ] 字体调大一点（终端 16-18 号）
- [ ] 关掉无关通知
