# API 调用样例（curl / PowerShell）

启动服务后，复制以下命令即可验证。

## 健康检查

```powershell
curl http://127.0.0.1:8000/api/health
```

返回示例：
```json
{"status": "ok", "docs": 0, "model": "deepseek-chat"}
```

## 1) 上传资料

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/upload `
    -F "file=@data/samples/travel_policy.md"
```

返回示例：
```json
{"doc_id": "a1b2c3d4", "filename": "travel_policy.md", "chunks": 4}
```

## 2) 列出已索引文档

```powershell
curl http://127.0.0.1:8000/api/docs
```

返回示例：
```json
[
  {"doc_id": "a1b2c3d4", "filename": "travel_policy.md", "chunks": 4},
  {"doc_id": "e5f6g7h8", "filename": "q1_report.md", "chunks": 3}
]
```

## 3) 问答（核心接口）

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/qa `
    -H "Content-Type: application/json" `
    -d '{"question":"差旅费报销标准是多少？","top_k":5}'
```

返回示例（节选）：
```json
{
  "answer": "差旅费报销标准按职级划分：\n1. 普通员工：高铁二等座、住宿每晚不超过 400 元、餐费每日 100 元 [1][2]。\n2. 经理级及以上：高铁一等座、住宿每晚不超过 600 元、餐费每日 200 元 [1][2]。\n所有交通住宿凭证需为正规发票或电子发票 PDF [3]。",
  "citations": [
    {
      "id": 1,
      "doc_id": "a1b2c3d4",
      "filename": "travel_policy.md",
      "chunk_idx": 1,
      "offset": [450, 950],
      "score": 0.7821,
      "preview": "三、交通费标准 - 普通员工：高铁二等座、经济舱机票..."
    }
  ]
}
```

### 测试样例 1：覆盖范围内的问题
- 问：「Q2 重点工作有哪些？」
- 预期：返回 ISO 27001 认证、西安交通项目验收等 4 项 + 对应 [n] 引用

### 测试样例 2：超出资料的问题（验证防幻觉）
- 问：「公司的年终奖政策是什么？」
- 预期：返回"资料中未提及"，不编造

## 4) 结构化摘要

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/summary `
    -H "Content-Type: application/json" `
    -d '{"doc_id":"a1b2c3d4"}'
```

返回示例（节选）：
```json
{
  "doc_id": "a1b2c3d4",
  "filename": "travel_policy.md",
  "summary": {
    "title": "差旅费报销管理制度（2025 修订版）",
    "abstract": "本制度规定公司员工因公出差产生的交通、住宿、餐饮报销标准与流程...",
    "key_points": [
      "出差前 3 个工作日提交申请",
      "交通费按职级分等",
      "住宿费一线城市上浮 30%",
      "凭证 15 个工作日内提交财务"
    ],
    "entities": {
      "persons": [],
      "orgs": ["人力资源部", "财务部"],
      "dates": ["2025 年 3 月 1 日"],
      "amounts": ["100 元", "400 元", "600 元", "1000 元"]
    },
    "action_items": []
  }
}
```
