import logging

from openai import OpenAI

from .config import settings

log = logging.getLogger("copilot.llm")

_client = OpenAI(
    api_key=settings.llm_api_key or "EMPTY",
    base_url=settings.llm_base_url,
)


def chat(messages: list[dict], temperature: float = 0.2, **kwargs) -> str:
    last = messages[-1]["content"][:80].replace("\n", " ")
    log.info("llm.chat model=%s msgs=%d head=%r", settings.llm_model, len(messages), last)
    resp = _client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        temperature=temperature,
        **kwargs,
    )
    content = resp.choices[0].message.content or ""
    log.info("llm.chat out_len=%d usage=%s", len(content), resp.usage)
    return content
