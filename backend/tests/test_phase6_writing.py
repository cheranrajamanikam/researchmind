"""Phase 6 tests: accepted-only import into manuscript, authorship ledger, AI-use disclosures, MD/LaTeX/BibTeX/DOCX exports, draft check."""
from __future__ import annotations

import importlib.util
import json

import pytest


def test_manuscript_only_imports_accepted_survey_and_tracks_ledger(uploaded, auth, project_id, fake_llm):
    fake_llm.script = lambda s, u: json.dumps({"sufficient": True, "answer": "Adaptive Retrieval obtains 44.5 exact match [1].", "used": [1]})
    paras = auth.post(f"/api/projects/{project_id}/survey/draft").json()
    assert len(paras) >= 2

    # Zero accepted -> import adds 0 (unaccepted AI text NEVER enters manuscript)
    imp0 = auth.post(f"/api/projects/{project_id}/manuscript/import-survey").json()
    assert imp0["imported"] == 0

    # Accept 1, edit 1, leave rest suggested
    auth.patch(f"/api/survey/paragraphs/{paras[0]['id']}", json={"action": "accept"})
    auth.patch(f"/api/survey/paragraphs/{paras[1]['id']}", json={"action": "edit", "edited_text": "Edited by author Rowan 2024."})

    imp1 = auth.post(f"/api/projects/{project_id}/manuscript/import-survey").json()
    assert imp1["imported"] == 2

    # Add human paragraph
    h = auth.post(f"/api/projects/{project_id}/manuscript/paragraphs", json={"section_title": "Conclusion", "text": "We conclude that further evaluation is required."})
    assert h.status_code == 201

    ms = auth.get(f"/api/projects/{project_id}/manuscript").json()
    origins = {p["origin"] for p in ms["paragraphs"]}
    assert origins == {"human", "ai_drafted_accepted", "ai_drafted_edited"}

    # Disclosure statements mention policy variance
    md = auth.get(f"/api/projects/{project_id}/disclosure.md")
    assert md.status_code == 200 and "policies vary" in md.text
    tex = auth.get(f"/api/projects/{project_id}/disclosure.tex")
    assert tex.status_code == 200 and "\\section*{AI-Use Disclosure}" in tex.text

    # Exports
    assert auth.get(f"/api/projects/{project_id}/export.md").status_code == 200
    assert "\\documentclass{article}" in auth.get(f"/api/projects/{project_id}/export.tex").text
    assert "@article{" in auth.get(f"/api/projects/{project_id}/export.bib").text
    if importlib.util.find_spec("docx") is not None:
        docx_r = auth.get(f"/api/projects/{project_id}/export.docx")
        assert docx_r.status_code == 200 and docx_r.content[:2] == b"PK"

    # Pre-submission checks & draft upload
    pre = auth.get(f"/api/projects/{project_id}/presubmission").json()
    assert "Analytical estimate" in pre["disclaimer"]
    chk = auth.post(
        f"/api/projects/{project_id}/draft-check",
        files=[("file", ("draft.md", b"Rowan et al. (2024) studies retrieval depth.", "text/markdown"))],
    )
    assert chk.status_code == 200
    assert chk.json()["words"] >= 5


def test_export_docx_when_installed(uploaded, auth, project_id):
    pytest.importorskip("docx")
    docx_r = auth.get(f"/api/projects/{project_id}/export.docx")
    assert docx_r.status_code == 200 and docx_r.content[:2] == b"PK"
