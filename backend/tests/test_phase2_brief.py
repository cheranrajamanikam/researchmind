"""Phase 2 tests: taxonomy schema validation, custom nodes, brief versioning, conflict detection, confirm checkpoint."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services import brief as brief_svc


def test_shipped_taxonomy_validates_against_schema():
    jsonschema = pytest.importorskip("jsonschema")
    tax_dir = Path(__file__).resolve().parents[1] / "app" / "data" / "taxonomy"
    schema = json.loads((tax_dir / "schema.json").read_text(encoding="utf-8"))
    data = json.loads((tax_dir / "v1.json").read_text(encoding="utf-8"))
    jsonschema.validate(instance=data, schema=schema)
    assert len(data["domains"]) >= 10
    assert brief_svc.load_shipped_taxonomy(validate=True)["version"] == "1.0.0"


def test_user_custom_taxonomy_node_does_not_mutate_shipped_file(auth):
    tax_dir = Path(__file__).resolve().parents[1] / "app" / "data" / "taxonomy"
    before = (tax_dir / "v1.json").read_text(encoding="utf-8")

    r = auth.post("/api/taxonomy/nodes", json={"level": "domain", "label": "Astrobiology"})
    assert r.status_code == 201
    merged = auth.get("/api/taxonomy").json()
    assert any(d["label"] == "Astrobiology" for d in merged["domains"])
    assert (tax_dir / "v1.json").read_text(encoding="utf-8") == before


def test_brief_versioning_conflict_skip_diff_and_confirm(auth, project_id):
    # Save draft v1 (multi-domain -> interdisciplinary)
    r1 = auth.post(
        f"/api/projects/{project_id}/brief",
        json={
            "domains": ["cs_ai", "healthcare_med"],
            "selections": {"cs_ai": {"subfields": ["Natural Language Processing"], "problem_types": ["Benchmarking"], "modalities": ["Text / Documents"]}},
            "constraints": {"target_venue": "Peer-reviewed Journal"},
            "skipped": ["healthcare_med.modalities"],
            "summary_notes": "Clinical RAG evaluation.",
        },
    )
    assert r1.status_code == 200
    b1 = r1.json()["brief"]
    assert b1["version"] == 1
    assert b1["interdisciplinary"] is True
    assert "healthcare_med.modalities" in b1["skipped"]

    # Confirm v1 -> advances Checkpoint 1
    c = auth.post(
        f"/api/projects/{project_id}/brief/confirm",
        json={"rationale": "Scope covers CS/AI and healthcare cleanly.", "version": 1},
    )
    assert c.status_code == 200
    assert c.json()["workflow"]["state"] == "brief_confirmed"
    assert c.json()["brief"]["status"] == "confirmed"

    # Saving after confirm creates v2 automatically
    r2 = auth.post(
        f"/api/projects/{project_id}/brief",
        json={
            "domains": ["cs_ai"],
            "selections": {"cs_ai": {"subfields": ["Information Retrieval & RAG"], "problem_types": ["Systematic Survey"], "modalities": ["Text / Documents"]}},
            "constraints": {},
            "skipped": [],
            "summary_notes": "Narrowed to RAG survey.",
            "base_version": 1,
        },
    )
    assert r2.status_code == 200
    assert r2.json()["brief"]["version"] == 2

    # Second tab submitting stale base_version=1 gets 409 BRIEF_VERSION_CONFLICT
    stale = auth.post(
        f"/api/projects/{project_id}/brief",
        json={"domains": ["physics"], "selections": {}, "constraints": {}, "skipped": [], "base_version": 1},
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "BRIEF_VERSION_CONFLICT"

    # Diff v1 -> v2
    diff = auth.get(f"/api/projects/{project_id}/brief/diff?v1=1&v2=2").json()
    assert diff["from_version"] == 1 and diff["to_version"] == 2
    assert any(ch["field"] == "domains" for ch in diff["changes"])


def test_brief_suggest_returns_ai_options_or_graceful_unavailable(auth, project_id, fake_llm):
    fake_llm.script = lambda s, u: json.dumps({"options": ["Retrieval evaluation", "Citation faithfulness"]})
    r = auth.post(f"/api/projects/{project_id}/brief/suggest", json={"level": "subfield", "context": {"domains": ["cs_ai"]}})
    assert r.status_code == 200
    assert r.json()["available"] is True
    assert r.json()["source"] == "ai"
    assert "Retrieval evaluation" in r.json()["options"]
