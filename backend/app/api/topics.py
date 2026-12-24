"""Topic suggestion, comparison matrix, prior-work check, and Checkpoint 2 routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import db_write_guard, get_db
from ..models import TopicCandidate, TopicCriterion, User, utcnow
from ..security import current_user
from ..services import discovery, settings_store
from ..services import topics as topic_svc
from ..services.errors import AppError
from ..services.llm import get_llm
from .deps import project_or_404

router = APIRouter(tags=["topics"], dependencies=[Depends(current_user)])


class TopicPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    framing: str | None = None
    open_gap: str | None = None
    status: str | None = None  # candidate | pinned | rejected
    rejection_reason: str | None = None
    user_scores: dict[str, float] | None = None


class TopicMergeIn(BaseModel):
    topic_ids: list[int] = Field(min_length=2)
    title: str = Field(min_length=3, max_length=300)


class TopicSelectIn(BaseModel):
    rationale: str = Field(min_length=5, max_length=4000)


class CriteriaIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    weight: float = Field(default=1.0, ge=0.0, le=100.0)


@router.get("/projects/{project_id}/topics")
def list_topics(project_id: int, include_rejected: bool = False, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    project_or_404(db, project_id)
    q = db.query(TopicCandidate).filter(TopicCandidate.project_id == project_id)
    if not include_rejected:
        q = q.filter(TopicCandidate.status != "rejected")
    return [topic_svc.candidate_out(t) for t in q.order_by(TopicCandidate.id.asc()).all()]


@router.post("/projects/{project_id}/topics/generate")
def generate_topics(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    return topic_svc.generate_topics(db, project_or_404(db, project_id))


@router.patch("/topics/{topic_id}")
def patch_topic(topic_id: int, body: TopicPatchIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    tc = db.get(TopicCandidate, topic_id)
    if not tc:
        raise AppError(404, "TOPIC_NOT_FOUND", "Topic candidate not found.")
    with db_write_guard():
        if body.title is not None:
            tc.title = body.title.strip()
        if body.framing is not None:
            tc.framing = body.framing
        if body.open_gap is not None:
            tc.open_gap = body.open_gap
        if body.status in ("candidate", "pinned", "rejected"):
            tc.status = body.status
        if body.rejection_reason is not None:
            tc.rejection_reason = body.rejection_reason
        if body.user_scores is not None:
            tc.user_scores = body.user_scores
        tc.updated_at = utcnow()
        db.commit()
    return topic_svc.candidate_out(tc)


@router.post("/projects/{project_id}/topics/merge", status_code=201)
def merge_topics(project_id: int, body: TopicMergeIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    return topic_svc.candidate_out(topic_svc.merge_topics(db, project_or_404(db, project_id), body.topic_ids, body.title))


@router.post("/topics/{topic_id}/prior-work")
def audit_topic_prior_work(topic_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    tc = db.get(TopicCandidate, topic_id)
    if not tc:
        raise AppError(404, "TOPIC_NOT_FOUND", "Topic candidate not found.")
    online = bool(settings_store.get_all(db).get("online_discovery", False))
    pw = discovery.prior_work(db, tc.project_id, f"{tc.title}. {tc.open_gap}", online, get_llm(db))
    with db_write_guard():
        tc.prior_work_summary = {"closest_count": len(pw["closest"]), "receipt_id": pw["receipt"]["id"], "notices": pw["notices"]}
        tc.updated_at = utcnow()
        db.commit()
    return pw


@router.post("/projects/{project_id}/topics/{topic_id}/select")
def select_topic(
    project_id: int,
    topic_id: int,
    body: TopicSelectIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return topic_svc.select_topic(db, project_or_404(db, project_id), topic_id, actor=user.name, rationale=body.rationale)


@router.get("/projects/{project_id}/topics/matrix")
def get_matrix(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    return topic_svc.compute_matrix(db, project_id)


@router.post("/projects/{project_id}/topics/criteria", status_code=201)
def add_criterion(project_id: int, body: CriteriaIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    with db_write_guard():
        c = TopicCriterion(project_id=project_id, name=body.name.strip(), weight=body.weight)
        db.add(c)
        db.commit()
    return {"id": c.id, "name": c.name, "weight": c.weight}


@router.delete("/topics/criteria/{criterion_id}", status_code=204)
def delete_criterion(criterion_id: int, db: Session = Depends(get_db)) -> None:
    c = db.get(TopicCriterion, criterion_id)
    if c:
        with db_write_guard():
            db.delete(c)
            db.commit()
