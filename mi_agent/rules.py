"""ERP (SAP + Salesforce) investigation rules. Owned by ERP-SAP-Basis; change via PR to this repo."""
from __future__ import annotations

GATHER = [
    ("sap.wp.status", {}),
    ("sap.enqueue.locks", {"table": "VBAK"}),
    ("sap.job.status", {"name": "ZBILL_MONTHEND"}),
    ("cpi.failed.messages", {"top": 3}),
    ("sfdc.order.backlog", {}),
    ("sfdc.trust.status", {}),
    ("sn.change.recent", {"ci": "sap-job-zbill-monthend"}),
]


def analyze(context: dict, d: dict) -> dict:
    wp = (d.get("sap.wp.status") or {}).get("dialog", {})
    locks = d.get("sap.enqueue.locks") or {}
    jobs = (d.get("sap.job.status") or {}).get("jobs", [])
    job = jobs[0] if jobs else {}
    cpi = (d.get("cpi.failed.messages") or {}).get("d", {})
    backlog = (d.get("sfdc.order.backlog") or {}).get("totalSize")
    trust = d.get("sfdc.trust.status") or {}
    changes = (d.get("sn.change.recent") or {}).get("changes", [])
    chg = next((c for c in changes if "parallel" in (c.get("short_description") or "").lower()), None)
    evidence = []
    if wp:
        evidence.append(f"SM50: {wp.get('busy')}/{wp.get('total')} dialog WPs busy, {wp.get('waiting_on_enqueue')} waiting on enqueue")
    if locks:
        evidence.append(f"SM12: {locks.get('entries')} VBAK locks, owner {locks.get('top_owner')}")
    if job:
        evidence.append(f"SM37: {job.get('jobname')} {job.get('status')}, {job.get('parallel_tasks')} parallel tasks")
    if cpi.get("__count"):
        evidence.append(f"CPI: {cpi['__count']} failed SFDC_Order_to_S4 messages")
    if backlog is not None:
        evidence.append(f"Salesforce: {backlog} activated orders not yet in SAP")
    evidence.append(f"Salesforce Trust ({trust.get('source', 'n/a')}): {trust.get('status', 'unknown')}")
    if chg:
        evidence.append(f"chg:{chg['number']} {chg['short_description']}")

    saturated = wp.get("busy_ratio", 0) >= 0.95
    job_bad = job.get("status") == "active" and int(job.get("parallel_tasks", 0)) > 8
    if saturated and job_bad:
        hyp = (f"Billing job ZBILL_MONTHEND is running in business hours with {job.get('parallel_tasks')} parallel tasks, "
               f"holding {locks.get('entries')} VBAK locks and exhausting all {wp.get('total')} dialog work processes. "
               f"SAP order creation (API_SALES_ORDER_SRV) fails, so the CPI iFlow fails and Salesforce orders queue"
               + (f" ({backlog})" if backlog is not None else "") + ". Salesforce itself is healthy."
               + (f" Parallelism was raised by {chg['number']}." if chg else ""))
        return {"status": "root_cause", "hypothesis": hyp, "confidence": 0.9 if chg else 0.85, "evidence": evidence,
                "proposed_actions": ["Cancel ZBILL_MONTHEND (RB-SAP-002 R1, Tier 3)",
                                     "Reschedule after 20:00 with <= 4 parallel tasks (R3)",
                                     "Replay failed CPI messages (R4)"]}
    if saturated:
        return {"status": "contributing", "hypothesis": "Dialog work processes saturated, cause not in SM37 jobs",
                "confidence": 0.5, "evidence": evidence, "proposed_actions": []}
    return {"status": "ruled_out", "hypothesis": "SAP dialog capacity and jobs look healthy", "confidence": 0.7,
            "evidence": evidence, "proposed_actions": []}
