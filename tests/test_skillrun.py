"""Skill packs sent by the platform: arguments from the request, results as evidence, run-skills without LOB rules."""
from mi_agent import graph, skillrun


def test_render_and_run(monkeypatch):
    calls = []
    monkeypatch.setattr(skillrun.tools, "call", lambda t, a, n=None: calls.append((t, a, n)) or {"ok": t})
    ctx = {"number": "INC1", "impacted_cis": ["ci-a"], "hosts": [],
           "skills": [{"id": "s1", "name": "S1", "instructions": "look", "steps": [
               {"tool": "sn.change.window", "args": {"cis": "{{impacted_cis}}", "host": "{{hosts.0|h1}}"}, "label": "changes"}]}]}
    r = skillrun.run(ctx)
    assert calls == [("sn.change.window", {"cis": ["ci-a"], "host": "h1"}, "INC1")] and r[0]["ok"]
    assert skillrun.evidence(r)[0].startswith("skill s1: changes:")
    assert "## Skill: S1" in skillrun.instructions({**ctx, "task": "t"}) and "## Task" in skillrun.instructions({**ctx, "task": "t"})
    f = graph.run_skills({**ctx, "llm": {"mode": "rules"}})
    assert f["status"] == "informational" and f["skills_used"] == ["s1"]


def test_denied_tool_does_not_fail_the_agent(monkeypatch):
    def deny(*a, **k):
        raise PermissionError("not granted")
    monkeypatch.setattr(skillrun.tools, "call", deny)
    r = skillrun.run({"number": "INC1", "skills": [{"id": "s", "steps": [{"tool": "x.y", "args": {}}]}]})
    assert not r[0]["ok"] and "not granted" in r[0]["error"]
