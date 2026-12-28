# mi-agent-erp: Northwind ERP Agent (SAP + Salesforce)

An LOB-owned agent for the **Northwind AI-led Major Incident Management** platform
([`mi-platform`](../mi-platform)). Owned and maintained by **ERP-SAP-Basis**.

Investigates SAP S/4HANA, SAP Integration Suite and Salesforce order-flow issues during major incidents.

## How it plugs in
- **Protocol:** an [A2A](https://a2a-protocol.org) server (subset): agent card at `/.well-known/agent-card.json`
  and JSON-RPC `message/send` at `/`. Auth: `X-API-Key` header, so no client ID or secret is needed.
- **Called by:** the MI Commander in `mi-platform` (activity `investigate_lob`) during the INVESTIGATING stage.
- **Tools:** only through the platform's governed tool API (`POST {MI_TOOLS_URL}/tools/<tool>` with `X-Agent-Key`).
  The platform checks the allow-list and tier, and writes the audit ledger. This agent is **read-only**;
  it proposes actions and never executes them.
- **Skill packs:** the platform may send skill packs (`skills` in the request) and grant the tools they need for
  that incident; `mi_agent/skillrun.py` runs their checks and adds the results to the evidence. A2A skill
  `run-skills` runs only the packs (used by workflow agent steps). See mi-platform docs/19.
- **Reasoning:** a LangGraph graph `gather → analyze → narrate`. `analyze` is this LOB's rules
  (`mi_agent/rules.py`), and `narrate` optionally calls your LiteLLM server when `LLM_MODE=live`.

## What the LOB owns here
| File | Purpose |
|---|---|
| `agent_profile.yaml` | Name, version, skills, tools used, owner |
| `mi_agent/rules.py` | What evidence to gather and how to judge it |
| `tests/` | The LOB's own regression tests |

## Run locally
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest -q
MI_TOOLS_URL=http://localhost:8000 MI_AGENT_KEY=<key from mi-platform .env> A2A_API_KEY=<A2A key> \
  uvicorn mi_agent.server:app --port 8501
curl -s localhost:8501/.well-known/agent-card.json
```

## Release
Tag a version (`git tag v0.1.1 && git push --tags`), then bump the pinned commit in `mi-platform`
(`git submodule update --remote agents/mi-agent-erp`) through a platform PR.
