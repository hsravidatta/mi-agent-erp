"""LangGraph investigation graph: gather (governed platform tools) → analyze (LOB rules) → narrate (optional LLM)."""
from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from mi_agent import PROFILE, llm, rules, tools


class S(TypedDict, total=False):
    context: dict
    data: dict[str, Any]
    finding: dict


def gather(s: S) -> S:
    data: dict[str, Any] = {}
    for name, args in rules.GATHER:
        try:
            data[name] = tools.call(name, args, s["context"]["number"])
        except Exception as exc:  # a failing tool makes the finding less certain, not the agent fail
            data[name] = {"_error": str(exc)}
    return {"data": data}


def analyze(s: S) -> S:
    f = rules.analyze(s["context"], s["data"])
    f.update({"lob": PROFILE["lob"], "agent": PROFILE["name"], "agent_version": PROFILE["version"]})
    return {"finding": f}


def narrate(s: S) -> S:
    f = s["finding"]
    text = llm.complete(f"You are the {PROFILE['lob']} specialist in a major incident. Restate this finding in two "
                        "factual sentences without adding facts.", f["hypothesis"])
    if text:
        f["narrative"] = text
    return {"finding": f}


g = StateGraph(S)
g.add_node("gather", gather)
g.add_node("analyze", analyze)
g.add_node("narrate", narrate)
g.add_edge(START, "gather")
g.add_edge("gather", "analyze")
g.add_edge("analyze", "narrate")
g.add_edge("narrate", END)
GRAPH = g.compile()


def investigate(context: dict) -> dict:
    calls = llm.start(context.get("llm"))
    f = GRAPH.invoke({"context": context})["finding"]
    if calls:
        f["llm_usage"] = list(calls)
    return f
