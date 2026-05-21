import json
import re

from .llm import chat

SUMMARY_PROMPT = """请对下列企业资料进行结构化摘要，仅输出 JSON（不要 markdown 代码块、不要其他文字）。

资料：
{text}

JSON schema：
{{
  "title": "推断的文档标题",
  "abstract": "100 字以内总览",
  "key_points": ["要点1", "要点2", "..."],
  "entities": {{
    "persons": [],
    "orgs": [],
    "dates": [],
    "amounts": []
  }},
  "action_items": ["待办或决策事项，可为空"]
}}
"""


def summarize(text: str) -> dict:
    prompt = SUMMARY_PROMPT.format(text=text[:8000])  # 截断防超 context
    reply = chat([{"role": "user", "content": prompt}], temperature=0.1)
    m = re.search(r"\{.*\}", reply, re.DOTALL)
    if not m:
        return {"raw": reply, "parse_error": "no JSON object found"}
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError as e:
        return {"raw": reply, "parse_error": str(e)}
