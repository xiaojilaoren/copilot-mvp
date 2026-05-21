# 真实排错记录

> 搭建过程中真实发生的三条问题，记录排查路径与决策——避免甩锅给 AI 让它瞎改代码。
> 都是真发生的，不是事后编的。

---

## 问题 1：openai 1.54.0 与 httpx 0.28 不兼容（依赖兼容性）

### 现象

第一次跑 `python scripts/cli.py ingest data/samples/travel_policy.md`，根本进不到业务逻辑：

```
File "C:\Users\A\copilot-mvp\app\llm.py", line 9, in <module>
    _client = OpenAI(...)
File ".../openai/_base_client.py", line 754, in __init__
    super().__init__(**kwargs)
TypeError: Client.__init__() got an unexpected keyword argument 'proxies'
```

### 排查路径

1. **看堆栈顶端**：错误在 `OpenAI(...)` 实例化时抛出，不是请求时——这是初始化阶段的依赖兼容问题，跟我的代码逻辑无关。
2. **看堆栈底端**：异常发生在 `httpx.Client.__init__()`，提示 `proxies` 参数不被认识。
3. **形成假设**：`openai` 在把某些参数（包括 `proxies`）转发给 `httpx`，而 `httpx` 某个版本把这个参数移除了。
4. **验证**：`pip show httpx` 输出 `Version: 0.28.1`。查 [httpx 0.28.0 release notes](https://github.com/encode/httpx/blob/master/CHANGELOG.md)：**"The deprecated `proxies=...` argument has now been removed."** —— 完全对应。
5. **找最小修复**：
   - 方案 A：升级 `openai`（需要 1.55.3+），但担心引入其它行为变化；
   - 方案 B：把 `httpx` 锁回 `<0.28`，影响面最小。
6. **选 B**，在 `requirements.txt` 加 `httpx<0.28`。

### 解决

```diff
  openai==1.54.0
+ httpx<0.28  # 0.28 移除了 Client.__init__ 的 proxies 参数，与 openai 1.54 不兼容
  sentence-transformers==3.2.1
```

### 反思

- **没有把堆栈丢给 AI 让它猜**。根因是依赖版本组合，AI 没看 `pip freeze` 时它的猜测会发散。
- **没用 try/except 把异常吞掉跑下去**——初始化错误吞掉后服务就是个空壳。
- **永久措施**：requirements.txt 写明 `httpx<0.28` 并加注释解释原因，下一个维护者不会无脑升级。

---

## 问题 2：embedding 模型下载失败 → 决策 pivot 到 TF-IDF（最关键一段）

### 现象

修好上一个问题后，CLI 卡在 `SentenceTransformer("BAAI/bge-small-zh-v1.5")`：

```
huggingface_hub.errors.LocalEntryNotFoundError: An error happened while trying
to locate the file on the Hub and we cannot find the requested files in the
local cache.
OSError: We couldn't connect to 'https://hf-mirror.com' to load the files
```

### 排查路径

1. **先排除"网络全断"假设**：

   ```powershell
   Invoke-WebRequest -Uri "https://hf-mirror.com" -Method Head -TimeoutSec 5
   # 返回 200，能通
   ```
   网络层正常。

2. **排除"Python 走不出去"假设**：

   ```python
   import urllib.request
   r = urllib.request.urlopen('https://hf-mirror.com/api/models/BAAI/bge-small-zh-v1.5')
   # status: 200，返回正确 JSON
   ```
   Python 也能直连。

3. **排除"HF_ENDPOINT 没生效"假设**：

   ```python
   from huggingface_hub import constants
   print(constants.ENDPOINT)
   # 'https://hf-mirror.com'，配置正确
   ```

4. **形成新假设**：API 通，文件下载不通——很可能 hf-mirror.com 对元数据 API 通，但对实际权重文件下载在抖动（国内镜像偶发问题）。
5. **决策点**：
   - 方案 A：继续与 hf-mirror 死磕（无限重试、换 ModelScope SDK、用 git LFS clone……）
   - 方案 B：**承认 LLM 生态在国内环境下天然不稳定，把检索后端做成可降级**——默认用 TF-IDF（scikit-learn，零外部模型下载），bge 作为可选升级。

### 解决

走方案 B。核心改动：
- `app/store.py` 重构为双 backend：`TfidfBackend`（默认）和 `EmbedBackend`（可选）；
- `.env` 加 `EMBEDDING_BACKEND=tfidf|embed` 切换；
- 两个 backend 暴露同一个 `add` / `search` 接口，调用方不感知。

TF-IDF 用 `char_wb` 2-3 gram，中文不需要外部分词器；测试效果：
- "差旅费报销标准" → 命中 travel_policy.md（score 0.10+，明显高于其它文档）
- "ISO 27001 认证" → 命中 q1_report.md
- "v2.4 算法路线图" → 命中 meeting_minutes.md
- "年终奖政策" → 全文档分数都 < 0.06（资料里确实没有，LLM 会回答"未提及"）

### 反思（面试可讲）

- **抗住"为了 AI 而 AI"的冲动**。如果一定要用 embedding 模型，整个 MVP 就被网络问题卡死。TF-IDF 在 MVP 体量（<10k chunks）下完全够用，且零外部依赖，演示时启动 1 秒。
- **把"失败"变成"设计点"**。原本是"被网络打败"，转换为"检索后端可配置、可降级"，这反而是更好的工程故事：MVP 默认零下载启动，向量化是可选的、按需启用的升级。
- **保留升级路径**。`EmbedBackend` 代码完整保留，未来网络可用时把 `EMBEDDING_BACKEND=embed` 即可切换。
- **没把锅甩给 AI**。AI 帮我写了 sklearn 适配代码，但"是否 pivot"是我的决策。
- **得到的教训**：在国内做 LLM 项目，所有依赖 HuggingFace 的链路都要有 fallback 方案，提前在设计时就考虑，不要等到 demo 当天再想。

---

## 问题 3：PowerShell 输出中文乱码

### 现象

`python scripts/cli.py search "差旅费报销标准"` 输出：

```
[0.1254] travel_policy.md #chunk0
  # ���÷ѱ��������ƶȣ�...
```

### 排查路径

1. 看文件本身：`Get-Content travel_policy.md -Encoding UTF8` 显示正常 → 文件是 UTF-8。
2. 看 Python 输出编码：`python -c "import sys; print(sys.stdout.encoding)"` → `cp936`。
3. 根因：Windows PowerShell 默认控制台编码是 cp936/GBK，Python 输出会按这个编码再编码，UTF-8 字节被当 GBK 解码就乱码。

### 解决

两层防护：

**Python 端**：在 `scripts/cli.py` 顶端：
```python
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
```

**PowerShell 端**（README 中说明）：
```powershell
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
```

### 反思

跨平台编码问题在 Windows 上格外常见，工具链能写死的（Python `reconfigure`）就写死，不要依赖用户记得设环境变量。
