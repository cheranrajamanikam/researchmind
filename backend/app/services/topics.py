"""Evidence-backed topic candidate generation, rejection memory, user-weighted matrix, and Checkpoint 2."""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from ..db import db_write_guard
from ..models import Paper, Project, TopicCandidate, TopicCriterion, utcnow
from . import brief as brief_svc
from . import discovery, settings_store
from .compare import find_conflicts
from .errors import AppError
from .gaps import build_gap_map
from .llm import get_llm
from .workflow import advance_checkpoint


def _norm_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()[:180]


def candidate_out(t: TopicCandidate) -> dict[str, Any]:
    return {
        "id": t.id,
        "project_id": t.project_id,
        "title": t.title,
        "framing": t.framing,
        "existing_work": t.existing_work,
        "open_gap": t.open_gap,
        "evidence": list(t.evidence or []),
        "evidence_status": t.evidence_status,
        "feasibility": dict(t.feasibility or {}),
        "risks": list(t.risks or []),
        "user_scores": dict(t.user_scores or {}),
        "prior_work_summary": dict(t.prior_work_summary or {}),
        "status": t.status,
        "rejection_reason": t.rejection_reason,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }


def _rejected_keys(db: Session, project_id: int) -> set[str]:
    rows = db.query(TopicCandidate.norm_key).filter(
        TopicCandidate.project_id == project_id, TopicCandidate.status == "rejected"
    ).all()
    return {r[0] for r in rows if r[0]}


def generate_topics(db: Session, project: Project, *, llm: Any = None) -> dict[str, Any]:
    cfg = settings_store.get_all(db)
    online = bool(cfg.get("online_discovery", False))
    n_papers = db.query(Paper).filter(Paper.project_id == project.id, Paper.chunk_count > 0).count()

    # Cold-start rule: never invent topics when library is empty and online discovery is off.
    if n_papers == 0 and not online:
        return {
            "status": "cold_start",
            "message": "Your library is empty and online discovery is off. Upload papers or enable online discovery in Settings before generating evidence-backed topics.",
            "actions": ["upload_papers", "enable_online_discovery"],
            "candidates": [],
        }

    client = llm or get_llm(db)
    brief_ctx = brief_svc.brief_context_text(db, project.id)
    gaps = build_gap_map(db, project.id, client)
    conflicts = find_conflicts(db, project.id, float(cfg.get("tolerance", 5)))
    rejected = _rejected_keys(db, project.id)

    drafts: list[dict[str, Any]] = []

    # Candidates grounded in limitation / future-work clusters from the library
    for c in gaps.get("clusters", [])[:5]:
        ev = [
            {"paper_id": s["paper_id"], "paper_title": s["paper_title"], "label": s["label"], "page": s["page"], "quote": s["quote"]}
            for s in c["statements"][:3]
        ]
        title = f"Investigating {c['label']} across library setups"
        drafts.append({
            "title": title,
            "framing": f"Examine the recurring limitation/future-work theme around '{c['label']}'." + (f" Brief context: {brief_ctx}" if brief_ctx else ""),
            "existing_work": f"Covered in {c['paper_count']} paper(s) with {c['statement_count']} statements.",
            "open_gap": f"Papers flag unresolved questions involving {c['label']}.",
            "evidence": ev,
            "evidence_status": "grounded" if ev else "insufficient evidence",
            "feasibility": {"data_availability": "Check existing benchmarks cited in excerpts", "compute": "Depends on baseline scale", "skills": "Evaluation & experimental design"},
            "risks": ["A dense cluster may indicate active work rather than an open gap.", "Verify newer publications outside this library."],
        })

    # Candidates grounded in candidate contradictions between library papers
    for cf in conflicts[:4]:
        ev = [
            {"paper_id": cf["a"]["paper_id"], "paper_title": cf["a"]["paper_title"], "label": cf["a"]["label"], "page": cf["a"]["page"], "quote": cf["a"]["quote"]},
            {"paper_id": cf["b"]["paper_id"], "paper_title": cf["b"]["paper_title"], "label": cf["b"]["label"], "page": cf["b"]["page"], "quote": cf["b"]["quote"]},
        ]
        title = f"Reconciling {cf['key']['method']} results on {cf['key']['dataset']} ({cf['key']['metric']})"
        drafts.append({
            "title": title,
            "framing": f"Controlled comparison explaining the {cf['relative_difference_pct']}% gap between {cf['a']['display']} and {cf['b']['display']}.",
            "existing_work": f"Both {cf['a']['label']} and {cf['b']['label']} report {cf['key']['metric']} on {cf['key']['dataset']}.",
            "open_gap": cf["candidate_experiment"],
            "evidence": ev,
            "evidence_status": "grounded",
            "feasibility": {"data_availability": f"{cf['key']['dataset']} dataset", "compute": "Moderate (re-running baselines)", "skills": "Controlled replication"},
            "risks": ["Original code or splits may be unavailable.", "Difference may stem from unreported preprocessing."],
        })

    # Optional online discovery supplementation (only when online_discovery is explicitly enabled)
    if online and len(drafts) < 5 and (brief_ctx or project.question):
        query_text = (brief_ctx or project.question)[:300]
        rec = discovery.run_discovery(db, project.id, query_text, None, True, client, kind="discovery", limit=6)
        for item in rec.get("results", [])[:3]:
            title = f"Extending directions from: {item['title'][:80]}"
            ev = []
            if item.get("paper_id") and item.get("why"):
                ev.append({"paper_id": item["paper_id"], "paper_title": item["title"], "label": item["source"], "page": item.get("page") or 1, "quote": item["why"]})
            drafts.append({
                "title": title,
                "framing": f"Online-discovered reference ({item['source']}) aligned with the project brief.",
                "existing_work": item.get("why") or "Abstract sentence unavailable.",
                "open_gap": "Needs closer reading of the full paper to confirm any open question.",
                "evidence": ev,
                "evidence_status": "grounded" if ev else "insufficient evidence",
                "feasibility": {"data_availability": "Unknown until PDF is read", "compute": "Unknown", "skills": "Literature synthesis"},
                "risks": ["Based on discovery metadata only; full text not yet read."],
            })

    # Filter out rejected keys & existing active norm_keys
    existing_keys = {
        r[0] for r in db.query(TopicCandidate.norm_key).filter(TopicCandidate.project_id == project.id).all() if r[0]
    }
    created: list[TopicCandidate] = []
    with db_write_guard():
        from .evidence import get_or_create_span

        for d in drafts[:10]:
            nk = _norm_key(d["title"])
            if not nk or nk in rejected or nk in existing_keys:
                continue
            existing_keys.add(nk)
            first_ev_id = None
            for ev_item in d["evidence"]:
                if isinstance(ev_item, dict) and ev_item.get("paper_id") and ev_item.get("quote"):
                    first_ev_id = get_or_create_span(
                        db, paper_id=int(ev_item["paper_id"]), page=int(ev_item.get("page") or 1), text=str(ev_item["quote"])
                    ).id
                    break
            tc = TopicCandidate(
                project_id=project.id,
                title=d["title"][:300],
                framing=d["framing"],
                existing_work=d["existing_work"],
                open_gap=d["open_gap"],
                evidence=d["evidence"],
                evidence_id=first_ev_id,
                evidence_status=d["evidence_status"],
                feasibility=d["feasibility"],
                risks=d["risks"],
                user_scores={},
                prior_work_summary={},
                status="candidate",
                norm_key=nk,
            )
            db.add(tc)
            created.append(tc)
        db.commit()

    all_active = (
        db.query(TopicCandidate)
        .filter(TopicCandidate.project_id == project.id, TopicCandidate.status != "rejected")
        .order_by(TopicCandidate.id.asc())
        .all()
    )
    return {
        "status": "ok" if all_active else "insufficient_evidence",
        "created_count": len(created),
        "excluded_rejected_count": len(rejected),
        "candidates": [candidate_out(t) for t in all_active],
        "note": "Candidates are analytical estimates derived from your library (and online search only if enabled). No AI score or novelty verdict is assigned.",
    }


def merge_topics(db: Session, project: Project, topic_ids: list[int], new_title: str) -> TopicCandidate:
    items = (
        db.query(TopicCandidate)
        .filter(TopicCandidate.project_id == project.id, TopicCandidate.id.in_(topic_ids))
        .all()
    )
    if len(items) < 2:
        raise AppError(422, "MERGE_REQUIRES_TWO", "Select at least two topic candidates to merge.")
    ev: list[dict[str, Any]] = []
    risks: list[str] = []
    for it in items:
        ev.extend(it.evidence or [])
        risks.extend(it.risks or [])
    with db_write_guard():
        merged = TopicCandidate(
            project_id=project.id,
            title=new_title.strip()[:300],
            framing=" | ".join(it.framing for it in items if it.framing),
            existing_work=" | ".join(it.existing_work for it in items if it.existing_work),
            open_gap=" | ".join(it.open_gap for it in items if it.open_gap),
            evidence=ev[:8],
            evidence_status="grounded" if ev else "insufficient evidence",
            feasibility=items[0].feasibility or {},
            risks=list(dict.fromkeys(risks))[:6],
            status="candidate",
            norm_key=_norm_key(new_title),
        )
        db.add(merged)
        for it in items:
            it.status = "merged"
            it.updated_at = utcnow()
        db.commit()
    return merged


def compute_matrix(db: Session, project_id: int) -> dict[str, Any]:
    criteria = (
        db.query(TopicCriterion)
        .filter(TopicCriterion.project_id == project_id)
        .order_by(TopicCriterion.id.asc())
        .all()
    )
    topics = (
        db.query(TopicCandidate)
        .filter(TopicCandidate.project_id == project_id, TopicCandidate.status.notin_(["rejected", "merged"]))
        .order_by(TopicCandidate.id.asc())
        .all()
    )
    total_w = sum(max(0.0, c.weight) for c in criteria)
    rows = []
    for t in topics:
        us = t.user_scores or {}
        if total_w > 0:
            weighted = sum(float(us.get(str(c.id), 0.0)) * max(0.0, c.weight) for c in criteria) / total_w
        else:
            weighted = None
        rows.append({
            "topic_id": t.id,
            "title": t.title,
            "status": t.status,
            "evidence_status": t.evidence_status,
            "user_scores": us,
            "user_weighted_total": round(weighted, 3) if weighted is not None else None,
        })
    if total_w > 0:
        rows.sort(key=lambda r: -(r["user_weighted_total"] or 0.0))
    return {
        "criteria": [{"id": c.id, "name": c.name, "weight": c.weight} for c in criteria],
        "rows": rows,
        "note": "Ordering uses ONLY the criteria weights and ratings you entered. No AI ranking or 'best topic' score is computed.",
    }


def select_topic(db: Session, project: Project, topic_id: int, *, actor: str, rationale: str) -> dict[str, Any]:
    tc = db.get(TopicCandidate, topic_id)
    if not tc or tc.project_id != project.id:
        raise AppError(404, "TOPIC_NOT_FOUND", "Topic candidate not found.")
    wf = advance_checkpoint(
        db,
        project,
        "topic_selected",
        actor=actor,
        rationale=rationale,
        artifact_version=1,
        confirmed=True,
        evidence=[{"paper_id": e.get("paper_id"), "page": e.get("page"), "quote": e.get("quote", "")} for e in (tc.evidence or [])[:3] if e.get("paper_id") and e.get("quote")],
        reopen=(project.workflow_state != "brief_confirmed"),
    )
    with db_write_guard():
        for other in db.query(TopicCandidate).filter(TopicCandidate.project_id == project.id, TopicCandidate.status == "selected").all():
            other.status = "pinned"
        tc.status = "selected"
        tc.updated_at = utcnow()
        db.commit()
    return {"topic": candidate_out(tc), "workflow": wf}
