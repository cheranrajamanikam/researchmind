"""Phase 5 tests: corpus-only citation edges, quote-verified concept edges, cluster renaming, GraphML/CSV/BibTeX exports."""
from __future__ import annotations

import xml.etree.ElementTree as ET


def test_graph_build_evidence_and_exports(uploaded, auth, project_id):
    g = auth.post(f"/api/projects/{project_id}/graph/build").json()
    assert len(g["nodes"]) >= 4
    paper_node_ids = {n["id"] for n in g["nodes"] if n["kind"] == "paper"}

    # Every citation edge connects corpus papers only
    for e in g["edges"]:
        if e["layer"] == "citation":
            assert e["source"] in paper_node_ids and e["target"] in paper_node_ids
        # Every concept edge has a verified verbatim quote in stored text
        if e["layer"] == "concept":
            assert e["paper_id"] and e["page"] and e["quote"]
            pages = auth.get(f"/api/papers/{e['paper_id']}/pages").json()
            text = next(p["text"] for p in pages if p["number"] == e["page"])
            assert " ".join(e["quote"].split()).lower() in " ".join(text.split()).lower()

    # Cluster renaming persists
    assert g["clusters"]
    cid = g["clusters"][0]["id"]
    rn = auth.patch(f"/api/graph/clusters/{cid}", json={"label": "RAG Faithfulness"})
    assert rn.status_code == 200
    g2 = auth.get(f"/api/projects/{project_id}/graph").json()
    assert any(c["label"] == "RAG Faithfulness" for c in g2["clusters"])

    # GraphML parses cleanly as valid XML
    xml_r = auth.get(f"/api/projects/{project_id}/graph/export.graphml")
    assert xml_r.status_code == 200
    root = ET.fromstring(xml_r.text)
    assert root.tag.endswith("graphml")

    # CSV and BibTeX exports
    assert auth.get(f"/api/projects/{project_id}/graph/export.csv").status_code == 200
    bib = auth.get(f"/api/projects/{project_id}/graph/export.bib")
    assert bib.status_code == 200 and "@article{" in bib.text
