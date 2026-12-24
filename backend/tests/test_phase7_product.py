"""Phase 7 tests: diagnostics endpoint, sample project onboarding, DB integrity, and soak loop."""
from __future__ import annotations

import json


def test_diagnostics_and_sample_project_onboarding(auth):
    d = auth.get("/api/system/diagnostics").json()
    assert d["db_integrity"]["ok"] is True
    assert d["migration_head"] == "0009"
    assert d["flags"]["cloud_enabled"] is False
    assert d["flags"]["online_discovery"] is False
    assert d["flags"]["pdf_fetch"] is False
    assert len(d["extras"]) >= 5

    sp = auth.post("/api/onboarding/sample-project")
    assert sp.status_code == 201
    assert sp.json()["papers_added"] == 4


def test_soak_journey_consistency(uploaded, auth, project_id, fake_llm):
    fake_llm.script = lambda s, u: json.dumps({"sufficient": True, "answer": "Adaptive Retrieval reports 44.5 exact match [1].", "used": [1]})
    for i in range(5):
        p = auth.post("/api/projects", json={"name": f"Soak {i}", "question": "Retrieval depth"}).json()
        pid = p["id"]
        auth.post(f"/api/projects/{pid}/brief", json={"domains": ["cs_ai"], "selections": {}, "constraints": {}, "skipped": []})
        c1 = auth.post(f"/api/projects/{pid}/brief/confirm", json={"rationale": f"Soak run {i}", "version": 1})
        assert c1.status_code == 200
        wf = auth.get(f"/api/projects/{pid}/workflow").json()
        assert wf["state"] == "brief_confirmed"
    diag = auth.get("/api/system/diagnostics").json()
    assert diag["db_integrity"]["ok"] is True
