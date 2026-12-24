"""Literature graph builder (citation, semantic clusters, concept/method/dataset) + exports."""
from __future__ import annotations

import csv
import io
import re
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Any

from sqlalchemy.orm import Session

from ..db import db_write_guard
from ..models import ExtractedField, GraphCluster, GraphEdge, Page, Paper, ResultRow
from .compare import paper_label
from .text import content_terms, split_sentences

COLORS = ["#2f6f68", "#3b6ea5", "#b87a24", "#6b5b95", "#9b4d5a", "#4a7c59"]
MAX_GRAPH_NODES = 500


def _surname_year(p: Paper) -> tuple[str, int | None]:
    first = [a.strip() for a in re.split(r",|;| and ", p.authors or "") if a.strip()]
    return (first[0].split()[-1].lower() if first else ""), p.year


def _verify_quote(pages_by_paper: dict[int, list[Page]], paper_id: int, page: int | None, quote: str) -> bool:
    needle = " ".join((quote or "").split()).lower()
    if not needle:
        return False
    pages = pages_by_paper.get(paper_id, [])
    for pg in pages:
        if page is not None and pg.number != page:
            continue
        if needle in " ".join((pg.text or "").split()).lower():
            return True
    return False


def build_graph(db: Session, project_id: int) -> dict[str, Any]:
    papers = db.query(Paper).filter(Paper.project_id == project_id).order_by(Paper.id.asc()).all()
    paper_ids = {p.id for p in papers}
    pages_by_paper: dict[int, list[Page]] = {
        p.id: db.query(Page).filter(Page.paper_id == p.id).order_by(Page.number.asc()).all() for p in papers
    }

    with db_write_guard():
        db.query(GraphEdge).filter(GraphEdge.project_id == project_id).delete()
        db.query(GraphCluster).filter(GraphCluster.project_id == project_id).delete()
        db.commit()

    new_edges: list[GraphEdge] = []

    # 1. Corpus-only citation edges (author-year text matches between corpus papers)
    cite_re = re.compile(r"\b([A-Z][A-Za-z\-']+)(?:\s+et\s+al\.?|\s+and\s+[A-Z][A-Za-z\-']+)?[,\s]*\(?\s*((?:19|20)\d{2})\s*\)?")
    seen_cite: set[tuple[int, int]] = set()
    for src in papers:
        for pg in pages_by_paper.get(src.id, []):
            for sent in split_sentences(pg.text):
                for m in cite_re.finditer(sent):
                    sy = (m.group(1).lower(), int(m.group(2)))
                    for dst in papers:
                        if dst.id == src.id or (src.id, dst.id) in seen_cite:
                            continue
                        if _surname_year(dst) == sy:
                            seen_cite.add((src.id, dst.id))
                            new_edges.append(GraphEdge(
                                project_id=project_id, layer="citation",
                                source_id=f"paper:{src.id}", target_id=f"paper:{dst.id}",
                                relation="cites", paper_id=src.id, page=pg.number, quote=sent[:1000], weight=1.0,
                            ))

    # 2. Concept / method / dataset edges from ExtractedField + ResultRow (quote-verified!)
    seen_concept: set[tuple[int, str]] = set()
    for f in db.query(ExtractedField).filter(ExtractedField.paper_id.in_(paper_ids)).all() if paper_ids else []:
        if f.name not in ("Method", "Dataset", "Model", "Metric") or f.status in ("not_reported", "rejected") or not f.value:
            continue
        if not _verify_quote(pages_by_paper, f.paper_id, f.page, f.quote):
            continue
        cid = f"concept:{f.name.lower()}:{re.sub(r'[^a-z0-9]+', '_', f.value.lower()).strip('_')[:50]}"
        if (f.paper_id, cid) in seen_concept:
            continue
        seen_concept.add((f.paper_id, cid))
        new_edges.append(GraphEdge(
            project_id=project_id, layer="concept",
            source_id=f"paper:{f.paper_id}", target_id=cid,
            relation=f.name.lower(), paper_id=f.paper_id, page=f.page, quote=f.quote[:1000], weight=1.0,
        ))
    for r in db.query(ResultRow).filter(ResultRow.paper_id.in_(paper_ids)).all() if paper_ids else []:
        if not _verify_quote(pages_by_paper, r.paper_id, r.page, r.quote):
            continue
        for label, val in (("dataset", r.dataset), ("method", r.method)):
            if not val:
                continue
            cid = f"concept:{label}:{re.sub(r'[^a-z0-9]+', '_', val.lower()).strip('_')[:50]}"
            if (r.paper_id, cid) in seen_concept:
                continue
            seen_concept.add((r.paper_id, cid))
            new_edges.append(GraphEdge(
                project_id=project_id, layer="concept",
                source_id=f"paper:{r.paper_id}", target_id=cid,
                relation=label, paper_id=r.paper_id, page=r.page, quote=r.quote[:1000], weight=1.0,
            ))

    # 3. Semantic clusters (scikit-learn TF-IDF + Agglomerative/KMeans if installed)
    clusters: list[GraphCluster] = []
    if papers:
        docs = [" ".join([p.title] + [pg.text[:600] for pg in pages_by_paper.get(p.id, [])[:2]]) for p in papers]
        k = max(1, min(len(papers), 3))
        labels = [0] * len(papers)
        try:
            from sklearn.cluster import KMeans  # type: ignore[import-not-found]
            from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore[import-not-found]

            if len(papers) >= 2:
                vec = TfidfVectorizer(stop_words="english", max_features=300)
                X = vec.fit_transform(docs)
                labels = [int(x) for x in KMeans(n_clusters=k, n_init=5, random_state=42).fit_predict(X)]
        except Exception:  # noqa: BLE001 - graceful fallback without scikit-learn
            labels = [i % k for i in range(len(papers))]

        grouped: dict[int, list[Paper]] = {}
        for p, lab in zip(papers, labels, strict=True):
            grouped.setdefault(lab, []).append(p)
        for idx, ps in sorted(grouped.items()):
            terms = Counter(t for p in ps for t in content_terms(p.title))
            lbl = " · ".join(t for t, _ in terms.most_common(3)) or f"Cluster {idx + 1}"
            clusters.append(GraphCluster(
                project_id=project_id,
                cluster_idx=idx,
                label=lbl[:200],
                color=COLORS[idx % len(COLORS)],
                paper_ids=[p.id for p in ps],
            ))

    with db_write_guard():
        from .evidence import get_or_create_span

        for e in new_edges:
            if e.paper_id is not None and e.page is not None and e.quote:
                e.evidence_id = get_or_create_span(db, paper_id=e.paper_id, page=e.page, text=e.quote).id
        db.add_all(new_edges)
        db.add_all(clusters)
        db.commit()
    return read_graph(db, project_id)


def read_graph(db: Session, project_id: int) -> dict[str, Any]:
    papers = db.query(Paper).filter(Paper.project_id == project_id).order_by(Paper.id.asc()).all()
    clusters = db.query(GraphCluster).filter(GraphCluster.project_id == project_id).order_by(GraphCluster.cluster_idx.asc()).all()
    edges = db.query(GraphEdge).filter(GraphEdge.project_id == project_id).order_by(GraphEdge.id.asc()).all()

    cluster_of: dict[int, GraphCluster] = {}
    for c in clusters:
        for pid in c.paper_ids or []:
            cluster_of[pid] = c

    in_deg: Counter[str] = Counter(e.target_id for e in edges if e.layer == "citation")
    nodes: list[dict[str, Any]] = []
    concept_nodes: dict[str, dict[str, Any]] = {}
    for p in papers:
        cl = cluster_of.get(p.id)
        nid = f"paper:{p.id}"
        nodes.append({
            "id": nid,
            "kind": "paper",
            "paper_id": p.id,
            "label": paper_label(p),
            "title": p.title,
            "year": p.year,
            "cluster_id": cl.id if cl else None,
            "cluster_label": cl.label if cl else "Unclustered",
            "color": cl.color if cl else "#2f6f68",
            "in_corpus_citations": in_deg.get(nid, 0),
        })
    for e in edges:
        if e.layer == "concept" and e.target_id not in concept_nodes:
            _, kind, slug = (e.target_id.split(":", 2) + ["", ""])[:3]
            concept_nodes[e.target_id] = {
                "id": e.target_id,
                "kind": "concept",
                "concept_type": kind,
                "label": slug.replace("_", " ").title(),
                "color": "#6b7280",
                "in_corpus_citations": 0,
            }

    all_nodes = nodes + list(concept_nodes.values())
    degraded = len(all_nodes) > MAX_GRAPH_NODES
    if degraded:
        all_nodes = all_nodes[:MAX_GRAPH_NODES]

    # Seminal (highest in-corpus citation count) & bridge (connects papers across clusters via shared concepts)
    seminal = sorted(nodes, key=lambda n: -n["in_corpus_citations"])[:5]
    concept_to_clusters: dict[str, set[int | None]] = {}
    concept_to_papers: dict[str, set[int]] = {}
    paper_map = {n["paper_id"]: n for n in nodes}
    for e in edges:
        if e.layer == "concept" and e.paper_id in paper_map:
            concept_to_clusters.setdefault(e.target_id, set()).add(paper_map[e.paper_id]["cluster_id"])
            concept_to_papers.setdefault(e.target_id, set()).add(e.paper_id)
    bridge_scores: Counter[int] = Counter()
    for cid, cls_set in concept_to_clusters.items():
        if len(cls_set) >= 2:
            for pid in concept_to_papers.get(cid, set()):
                bridge_scores[pid] += len(cls_set)
    bridges = [paper_map[pid] for pid, _ in bridge_scores.most_common(5) if pid in paper_map]

    return {
        "nodes": all_nodes,
        "edges": [
            {
                "id": e.id, "layer": e.layer, "source": e.source_id, "target": e.target_id,
                "relation": e.relation, "paper_id": e.paper_id, "page": e.page, "quote": e.quote, "weight": e.weight,
            }
            for e in edges
        ],
        "clusters": [
            {"id": c.id, "cluster_idx": c.cluster_idx, "label": c.label, "color": c.color, "paper_ids": c.paper_ids or []}
            for c in clusters
        ],
        "seminal": seminal,
        "bridges": bridges,
        "degraded": degraded,
        "degraded_message": f"Graph exceeds {MAX_GRAPH_NODES} nodes; showing first {MAX_GRAPH_NODES}. Filter by year or cluster." if degraded else "",
        "how_computed": "Analytical estimate, not proof. Citation edges match author+year mentions strictly inside corpus papers. Concept edges come from verified quotes in extracted fields. Seminal lists order by in-corpus citation count; bridge lists count concepts spanning multiple semantic clusters.",
    }


def export_graphml(graph: dict[str, Any]) -> str:
    root = ET.Element("graphml", {"xmlns": "http://graphml.graphdrawing.org/xmlns"})
    g = ET.SubElement(root, "graph", {"id": "G", "edgedefault": "directed"})
    for n in graph["nodes"]:
        el = ET.SubElement(g, "node", {"id": n["id"]})
        d = ET.SubElement(el, "data", {"key": "label"})
        d.text = str(n["label"])
    for e in graph["edges"]:
        el = ET.SubElement(g, "edge", {"id": f"e{e['id']}", "source": e["source"], "target": e["target"]})
        d = ET.SubElement(el, "data", {"key": "layer"})
        d.text = e["layer"]
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def export_edges_csv(graph: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "layer", "source", "target", "relation", "paper_id", "page", "quote"])
    for e in graph["edges"]:
        w.writerow([e["id"], e["layer"], e["source"], e["target"], e["relation"], e["paper_id"] or "", e["page"] or "", (e["quote"] or "").replace("\n", " ")])
    return buf.getvalue()


def export_bibtex(db: Session, project_id: int) -> str:
    papers = db.query(Paper).filter(Paper.project_id == project_id).order_by(Paper.id.asc()).all()
    entries = []
    for p in papers:
        key = re.sub(r"[^a-z0-9]", "", (p.authors.split(",")[0].split()[-1].lower() if p.authors else "paper")) + str(p.year or "nd") + f"p{p.id}"
        entries.append(
            f"@article{{{key},\n"
            f"  title = {{{p.title}}},\n"
            f"  author = {{{p.authors or 'Unknown'}}},\n"
            f"  year = {{{p.year or ''}}},\n"
            f"  journal = {{{p.venue or 'Corpus'}}},\n"
            f"}}"
        )
    return "\n\n".join(entries) + ("\n" if entries else "")
