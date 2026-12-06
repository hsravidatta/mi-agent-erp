"""Optional narrative through your LiteLLM server (LLM_MODE=live). Default 'rules' = no LLM call.

Each call is noted (see start()) (model, input/output tokens, latency) and sent back with the finding as
`llm_usage`, so the MI Cockpit can meter this agent's AI usage per incident."""
from __future__ import annotations

import contextvars
import os
import time

_calls: contextvars.ContextVar[list] = contextvars.ContextVar("llm_calls", default=[])


def start() -> list[dict]:
    """A fresh call list for one investigation (safe when several run at once)."""
    lst: list[dict] = []
    _calls.set(lst)
    return lst


def complete(system: str, user: str) -> str | None:
    if os.environ.get("LLM_MODE", "rules") != "live" or not os.environ.get("LITELLM_BASE_URL"):
        return None
    model = os.environ.get("LITELLM_MODEL_FAST", "mi-fast")
    t0 = time.monotonic()
    try:
        from langchain_openai import ChatOpenAI
        llm = ChatOpenAI(base_url=os.environ["LITELLM_BASE_URL"].rstrip("/") + "/v1",
                         api_key=os.environ.get("LITELLM_API_KEY", "none"),
                         model=model, max_tokens=200, temperature=0.2, timeout=30)
        msg = llm.invoke([("system", system), ("user", user)])
    except Exception:
        _calls.get().append({"alias": "fast", "model": model, "input_tokens": len(system + user) // 4, "output_tokens": 0,
                      "latency_ms": int((time.monotonic() - t0) * 1000), "ok": False})
        return None
    um = getattr(msg, "usage_metadata", None) or {}
    meta = getattr(msg, "response_metadata", None) or {}
    _calls.get().append({"alias": "fast", "model": meta.get("model_name") or model,
                  "input_tokens": um.get("input_tokens") or len(system + user) // 4,
                  "output_tokens": um.get("output_tokens") or len(str(msg.content)) // 4,
                  "latency_ms": int((time.monotonic() - t0) * 1000), "ok": True})
    return str(msg.content)
