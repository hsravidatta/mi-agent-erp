"""A2A server (subset of the Agent2Agent protocol): agent card + JSON-RPC message/send.

The MI Commander (mi-platform) delegates investigations here. Auth: X-API-Key header (no client ID/secret).
Run: uvicorn mi_agent.server:app --port 8501
"""
from __future__ import annotations

import os
import uuid

from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse

from mi_agent import PROFILE
from mi_agent.graph import investigate, run_skills

app = FastAPI(title=PROFILE["name"])
API_KEY = os.environ.get("A2A_API_KEY", "a2a-dev-key")
PUBLIC_URL = os.environ.get("AGENT_PUBLIC_URL", f"http://localhost:{PROFILE['port']}")


@app.get("/.well-known/agent-card.json")
def agent_card() -> dict:
    return {
        "name": PROFILE["name"],
        "description": PROFILE["description"],
        "version": PROFILE["version"],
        "protocolVersion": "0.3.0",
        "url": PUBLIC_URL + "/",
        "provider": {"organization": "Northwind Global", "team": PROFILE["owner_group"]},
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "skills": [{"id": s["id"], "name": s["name"], "description": s["description"], "tags": s.get("tags", [])}
                   for s in PROFILE["skills"]],
        "securitySchemes": {"apiKey": {"type": "apiKey", "in": "header", "name": "X-API-Key"}},
        "security": [{"apiKey": []}],
    }


def _err(rid, code: int, message: str) -> JSONResponse:
    return JSONResponse({"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}})


@app.post("/")
async def jsonrpc(request: Request, x_api_key: str = Header("")) -> JSONResponse:
    body = await request.json()
    rid = body.get("id")
    if x_api_key != API_KEY:
        return _err(rid, -32001, "unauthorized")
    if body.get("method") != "message/send":
        return _err(rid, -32601, "method not supported (this agent implements message/send)")
    parts = ((body.get("params") or {}).get("message") or {}).get("parts", [])
    data = next((p.get("data") for p in parts if p.get("kind") == "data"), None) or {}
    if not data.get("number"):
        return _err(rid, -32602, "data part with 'number' (incident) required")
    finding = run_skills(data) if data.get("skill") == "run-skills" else investigate(data)
    return JSONResponse({"jsonrpc": "2.0", "id": rid, "result": {
        "kind": "message", "role": "agent", "messageId": uuid.uuid4().hex,
        "parts": [{"kind": "text", "text": finding["hypothesis"]}, {"kind": "data", "data": finding}]}})


@app.get("/healthz")
def health() -> dict:
    return {"ok": True, "agent": PROFILE["name"], "version": PROFILE["version"]}
