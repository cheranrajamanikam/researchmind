"""Phase 3 tests: cold start, grounded topic candidates, rejection memory, user-weighted matrix, Checkpoint 2."""
from __future__ import annotations


def test_topic_cold_start_when_library_empty_and_online_off(auth, project_id):
    r = auth.post(f"/api/projects/{project_id}/topics/generate")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "cold_start"
    assert body["candidates"] == []
    assert "upload_papers" in body["actions"]


def test_topic_generation_rejection_matrix_and_select_checkpoint(uploaded, auth, project_id):
    # Confirm Checkpoint 1 first so Checkpoint 2 is legal
    auth.post(f"/api/projects/{project_id}/brief", json={"domains": ["cs_ai"], "selections": {}, "constraints": {}, "skipped": []})
    c1 = auth.post(f"/api/projects/{project_id}/brief/confirm", json={"rationale": "Confirmed CS/AI brief.", "version": 1})
    assert c1.status_code == 200

    gen = auth.post(f"/api/projects/{project_id}/topics/generate").json()
    assert gen["status"] == "ok"
    assert len(gen["candidates"]) >= 2

    # Every grounded candidate carries real quote evidence
    first = gen["candidates"][0]
    assert first["evidence_status"] == "grounded"
    assert len(first["evidence"]) >= 1
    assert first["evidence"][0]["quote"]

    # Reject second topic -> remembered on regeneration
    second = gen["candidates"][1]
    rej = auth.patch(f"/api/topics/{second['id']}", json={"status": "rejected", "rejection_reason": "Out of scope"})
    assert rej.status_code == 200
    gen2 = auth.post(f"/api/projects/{project_id}/topics/generate").json()
    assert all(c["id"] != second["id"] for c in gen2["candidates"])
    assert gen2["excluded_rejected_count"] >= 1

    # User-weighted comparison matrix
    crit = auth.post(f"/api/projects/{project_id}/topics/criteria", json={"name": "Feasibility", "weight": 2.0}).json()
    auth.patch(f"/api/topics/{first['id']}", json={"user_scores": {str(crit["id"]): 5}})
    mat = auth.get(f"/api/projects/{project_id}/topics/matrix").json()
    assert mat["rows"][0]["topic_id"] == first["id"]
    assert mat["rows"][0]["user_weighted_total"] == 5.0

    # Selecting topic records Checkpoint 2
    sel = auth.post(f"/api/projects/{project_id}/topics/{first['id']}/select", json={"rationale": "Matches dataset availability."})
    assert sel.status_code == 200
    assert sel.json()["workflow"]["state"] == "topic_selected"
