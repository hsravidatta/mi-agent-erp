"""Client for the MI platform's governed tool API. Every call is checked (allow-list + tier) and audited
by the platform. This agent can only read; write actions are executor-only on the platform side."""
from __future__ import annotations

import os

import httpx

TOOLS_URL = os.environ.get("MI_TOOLS_URL", "http://localhost:8000")
AGENT_KEY = os.environ.get("MI_AGENT_KEY", "")


def call(tool: str, args: dict, incident: str | None = None) -> dict:
    r = httpx.post(f"{TOOLS_URL}/tools/{tool}", json={"args": args, "incident": incident},
                   headers={"X-Agent-Key": AGENT_KEY}, timeout=20)
    if r.status_code == 403:
        raise PermissionError(r.json().get("detail", "denied"))
    r.raise_for_status()
    return r.json() or {}
