"""Skill packs from the MI platform: run their steps through the governed tool API and hand their instructions to the
LLM. The platform sends the packs (and grants the tools they need for this incident) in the A2A request:
`skills: [{id, name, version, instructions, steps: [{tool, args, label}]}]`. Arguments are filled from the request:
`{{impacted_cis.0}}`, `{{hosts}}`, `{{service|fallback}}` …  A value that is only one placeholder keeps its type."""
from __future__ import annotations

import json
import re
from typing import Any

from mi_agent import tools

_PH = re.compile(r"\{\{\s*([a-zA-Z0-9_.]+)\s*(?:\|([^}]*))?\}\}")


def _lookup(ctx: dict, path: str) -> Any:
    cur: Any = ctx
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit():
            cur = cur[int(part)] if int(part) < len(cur) else None
        else:
            return None
    return cur


def render(args: dict, ctx: dict) -> dict:
    def one(v: Any) -> Any:
        if isinstance(v, str):
            m = _PH.fullmatch(v.strip())
            if m:
                got = _lookup(ctx, m.group(1))
                return got if got not in (None, "", []) else (m.group(2) if m.group(2) is not None else None)
            return _PH.sub(lambda mm: str(_lookup(ctx, mm.group(1)) or mm.group(2) or ""), v)
        if isinstance(v, dict):
            return {k: one(x) for k, x in v.items()}
        if isinstance(v, list):
            return [one(x) for x in v]
        return v
    return {k: x for k, x in ((k, one(v)) for k, v in (args or {}).items()) if x is not None}


def run(ctx: dict) -> list[dict]:
    out = []
    for pack in ctx.get("skills") or []:
        for st in pack.get("steps") or []:
            args = render(st.get("args") or {}, ctx)
            r = {"skill": pack.get("id"), "tool": st.get("tool"), "label": st.get("label") or st.get("tool"), "args": args}
            try:
                r["result"], r["ok"] = tools.call(st["tool"], args, ctx.get("number")), True
            except Exception as exc:          # denied or failing: the finding notes it, the agent carries on
                r["ok"], r["error"] = False, str(exc)[:200]
            out.append(r)
    return out


def evidence(results: list[dict]) -> list[str]:
    def short(v: Any) -> str:
        s = json.dumps(v, default=str, ensure_ascii=False)
        return s if len(s) <= 160 else s[:159] + "…"
    return [f"skill {r['skill']}: {r['label']}: " + (short(r.get("result")) if r["ok"] else f"not run ({r['error']})")
            for r in results]


def instructions(ctx: dict) -> str:
    parts = [f"## Skill: {p.get('name')}\n{p.get('instructions', '')}" for p in ctx.get("skills") or [] if p.get("instructions")]
    if ctx.get("task"):
        parts.append(f"## Task for this step\n{ctx['task']}")
    return "\n\n".join(parts)
