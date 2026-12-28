"""LangGraph investigation graph: gather (governed platform tools, plus the steps of any skill packs the platform
sent) → analyze (LOB rules) → narrate (optional LLM, following the packs' instructions)."""
from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from mi_agent import PROFILE, llm, rules, skillrun, tools


class S(TypedDict, total=False):
    context: dict
    data: dict[str, Any]
    skill_results: list
    finding: dict


def gather(s: S) -> S:
    data: dict[str, Any] = {}
    for name, args in rules.GATHER:
        try:
            data[name] = tools.call(name, args, s["context"]["number"])
        except Exception as exc:  # a failing tool makes the finding less certain, not the agent fail
            data[name] = {"_error": str(exc)}
    return {"data": data, "skill_results": skillrun.run(s["context"])}


def analyze(s: S) -> S:
    f = rules.analyze(s["context"], s["data"])
    f.update({"lob": PROFILE["lob"], "agent": PROFILE["name"], "agent_version": PROFILE["version"]})
    sr = s.get("skill_results") or []
    if sr:
        f["evidence"] = list(f.get("evidence") or []) + skillrun.evidence(sr)
        f["skills_used"] = sorted({r["skill"] for r in sr})
        f["skill_results"] = sr
    return {"finding": f}


def narrate(s: S) -> S:
    f = s["finding"]
    extra = skillrun.instructions(s["context"])
    text = llm.complete(f"You are the {PROFILE['lob']} specialist in a major incident. Restate this finding in two "
                        "factual sentences without adding facts." + (f"\n\nFollow these skills:\n{extra}" if extra else ""),
                        f["hypothesis"] + ("\n\nEvidence:\n" + "\n".join(f.get("evidence", [])[:20]) if extra else ""))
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


def run_skills(context: dict) -> dict:
    """A2A skill 'run-skills': only the steps of the skill packs sent (no LOB rules), e.g. for an agent step after
    declaration or after resolution. Read-only like everything else."""
    calls = llm.start(context.get("llm"))
    sr = skillrun.run(context)
    ok = [r for r in sr if r["ok"]]
    f = {"lob": PROFILE["lob"], "agent": PROFILE["name"], "agent_version": PROFILE["version"], "status": "informational",
         "confidence": 0.3, "evidence": skillrun.evidence(sr), "skills_used": sorted({r["skill"] for r in sr}),
         "skill_results": sr,
         "hypothesis": (f"Ran {len(sr)} skill step(s), {len(ok)} answered" if sr else "No skill steps were sent")}
    extra = skillrun.instructions(context)
    if extra and sr:
        text = llm.complete(f"You are the {PROFILE['lob']} specialist in a major incident. Using only this evidence, "
                            f"report in at most 4 lines.\n\n{extra}", "\n".join(f["evidence"][:20]))
        if text:
            f["narrative"] = f["hypothesis"] = text
    if calls:
        f["llm_usage"] = list(calls)
    return f
