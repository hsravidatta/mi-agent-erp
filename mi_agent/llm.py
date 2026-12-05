"""Optional narrative through your LiteLLM server (LLM_MODE=live). Default 'rules' = no LLM call."""
from __future__ import annotations

import os


def complete(system: str, user: str) -> str | None:
    if os.environ.get("LLM_MODE", "rules") != "live" or not os.environ.get("LITELLM_BASE_URL"):
        return None
    try:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(base_url=os.environ["LITELLM_BASE_URL"].rstrip("/") + "/v1",
                         api_key=os.environ.get("LITELLM_API_KEY", "none"),
                         model=os.environ.get("LITELLM_MODEL_FAST", "mi-fast"), max_tokens=200, temperature=0.2, timeout=30)
        return str(llm.invoke([("system", system), ("user", user)]).content)
    except Exception:
        return None
