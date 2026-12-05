from mi_agent import rules


def test_root_cause_when_job_exhausts_wps():
    d = {"sap.wp.status": {"dialog": {"busy": 20, "total": 20, "busy_ratio": 1.0, "waiting_on_enqueue": 20}},
         "sap.enqueue.locks": {"entries": 1840, "top_owner": "ZBILL_MONTHEND"},
         "sap.job.status": {"jobs": [{"jobname": "ZBILL_MONTHEND", "status": "active", "parallel_tasks": 32}]},
         "cpi.failed.messages": {"d": {"__count": "40", "results": []}},
         "sfdc.order.backlog": {"totalSize": 120}, "sfdc.trust.status": {"status": "OK", "source": "emulated"},
         "sn.change.recent": {"changes": [{"number": "CHG0031902", "short_description": "Increase ZBILL_MONTHEND parallel tasks 4 -> 32"}]}}
    f = rules.analyze({"number": "INC1"}, d)
    assert f["status"] == "root_cause" and f["confidence"] >= 0.9 and "CHG0031902" in f["hypothesis"]


def test_ruled_out_when_healthy():
    d = {"sap.wp.status": {"dialog": {"busy": 4, "total": 20, "busy_ratio": 0.2, "waiting_on_enqueue": 0}},
         "sap.job.status": {"jobs": [{"jobname": "ZBILL_MONTHEND", "status": "scheduled", "parallel_tasks": 4}]}}
    assert rules.analyze({"number": "INC1"}, d)["status"] == "ruled_out"
