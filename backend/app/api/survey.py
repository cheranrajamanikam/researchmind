"""Literature survey pipeline API routes covering Checkpoints 3 through 8."""
from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import db_write_guard, get_db
from ..models import (
    AcquisitionAttempt,
    PaperCard,
    ScreeningItem,
    SearchPlan,
    SurveyParagraph,
    User,
    utcnow,
)
from ..security import current_user
from ..services import survey as survey_svc
from ..services.errors import AppError
from ..services.workflow import advance_checkpoint
from .deps import project_or_404

router = APIRouter(tags=["survey"], dependencies=[Depends(current_user)])


class PlanPatchIn(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=10)
    sources: list[str] = Field(default_factory=list)


class CheckpointIn(BaseModel):
    rationale: str = Field(min_length=5, max_length=4000)


class ScreeningPatchIn(BaseModel):
    decision: str  # include | exclude | maybe | pending
    exclude_reason: str = ""


class ScreeningBulkIn(BaseModel):
    item_ids: list[int] = Field(min_length=1)
    decision: str
    exclude_reason: str = ""


class CardCheckIn(BaseModel):
    agreed: bool
    note: str = ""


class OutlineIn(BaseModel):
    sections: list[dict[str, str]] = Field(min_length=1, max_length=20)


class ParagraphActionIn(BaseModel):
    action: str  # accept | edit | reject
    edited_text: str | None = None


# ------------------------------------------------------------------ Checkpoint 3: Search plan


@router.get("/projects/{project_id}/survey/plan")
def get_plan(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    p = db.query(SearchPlan).filter(SearchPlan.project_id == project_id).order_by(SearchPlan.id.desc()).first()
    if not p:
        return {"exists": False, "plan": None}
    return {"exists": True, "plan": {"id": p.id, "queries": p.queries, "sources": p.sources, "status": p.status, "receipt_id": p.receipt_id}}


@router.post("/projects/{project_id}/survey/plan/draft")
def draft_plan(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    p = survey_svc.draft_search_plan(db, project_or_404(db, project_id))
    return {"id": p.id, "queries": p.queries, "sources": p.sources, "status": p.status, "receipt_id": p.receipt_id}


@router.patch("/survey/plans/{plan_id}")
def patch_plan(plan_id: int, body: PlanPatchIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    p = db.get(SearchPlan, plan_id)
    if not p:
        raise AppError(404, "PLAN_NOT_FOUND", "Search plan not found.")
    with db_write_guard():
        p.queries = [q.strip()[:100] for q in body.queries if q.strip()]
        if body.sources:
            p.sources = body.sources
        p.updated_at = utcnow()
        db.commit()
    return {"id": p.id, "queries": p.queries, "sources": p.sources, "status": p.status}


@router.post("/projects/{project_id}/survey/plan/{plan_id}/approve")
def approve_plan(project_id: int, plan_id: int, body: CheckpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    p = db.get(SearchPlan, plan_id)
    if not p or p.project_id != project_id:
        raise AppError(404, "PLAN_NOT_FOUND", "Search plan not found.")
    wf = advance_checkpoint(db, project, "search_plan_approved", actor=user.name, rationale=body.rationale, artifact_version=1, confirmed=True, reopen=(project.workflow_state != "topic_selected"))
    with db_write_guard():
        p.status = "approved"
        p.updated_at = utcnow()
        db.commit()
    return {"plan": {"id": p.id, "status": p.status, "queries": p.queries}, "workflow": wf}


@router.post("/projects/{project_id}/survey/plan/{plan_id}/execute")
def execute_plan(project_id: int, plan_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    p = db.get(SearchPlan, plan_id)
    if not p or p.project_id != project_id:
        raise AppError(404, "PLAN_NOT_FOUND", "Search plan not found.")
    if p.status == "draft":
        raise AppError(409, "CHECKPOINT_REQUIRED", "Approve the search plan (Checkpoint 3) before executing it.")
    return survey_svc.execute_search_plan(db, project, p)


# ------------------------------------------------------------------ Checkpoint 4: Screening & PRISMA


@router.get("/projects/{project_id}/survey/screening")
def list_screening(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    items = db.query(ScreeningItem).filter(ScreeningItem.project_id == project_id).order_by(ScreeningItem.id.asc()).all()
    return {
        "prisma": survey_svc.prisma_counts(db, project_id),
        "items": [
            {
                "id": i.id, "title": i.title, "authors": i.authors, "year": i.year, "source": i.source,
                "url": i.url, "oa_pdf_url": i.oa_pdf_url, "paper_id": i.paper_id,
                "ai_suggestion": i.ai_suggestion, "ai_reason_quote": i.ai_reason_quote,
                "decision": i.decision, "exclude_reason": i.exclude_reason,
            }
            for i in items
        ],
    }


@router.patch("/survey/screening/{item_id}")
def patch_screening(item_id: int, body: ScreeningPatchIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    it = db.get(ScreeningItem, item_id)
    if not it:
        raise AppError(404, "SCREENING_ITEM_NOT_FOUND", "Screening item not found.")
    if body.decision not in ("include", "exclude", "maybe", "pending"):
        raise AppError(422, "INVALID_DECISION", "Decision must be include, exclude, maybe, or pending.")
    with db_write_guard():
        it.decision = body.decision
        it.exclude_reason = body.exclude_reason[:200]
        it.updated_at = utcnow()
        db.commit()
    return {"id": it.id, "decision": it.decision, "prisma": survey_svc.prisma_counts(db, it.project_id)}


@router.post("/projects/{project_id}/survey/screening/bulk")
def bulk_screening(project_id: int, body: ScreeningBulkIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    if body.decision not in ("include", "exclude", "maybe", "pending"):
        raise AppError(422, "INVALID_DECISION", "Decision must be include, exclude, maybe, or pending.")
    with db_write_guard():
        rows = db.query(ScreeningItem).filter(ScreeningItem.project_id == project_id, ScreeningItem.id.in_(body.item_ids)).all()
        for r in rows:
            r.decision = body.decision
            r.exclude_reason = body.exclude_reason[:200]
            r.updated_at = utcnow()
        db.commit()
    return {"updated": len(rows), "prisma": survey_svc.prisma_counts(db, project_id)}


@router.get("/projects/{project_id}/survey/prisma.csv", response_class=PlainTextResponse)
def export_prisma_csv(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    project_or_404(db, project_id)
    counts = survey_svc.prisma_counts(db, project_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["stage", "count"])
    for k in ("identified", "deduplicated", "screened", "pending", "included", "maybe", "excluded"):
        w.writerow([k, counts[k]])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


@router.post("/projects/{project_id}/survey/screening/complete")
def complete_screening(project_id: int, body: CheckpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    wf = advance_checkpoint(db, project, "screening_complete", actor=user.name, rationale=body.rationale, artifact_version=1, confirmed=True, reopen=(project.workflow_state != "search_plan_approved"))
    return {"prisma": survey_svc.prisma_counts(db, project_id), "workflow": wf}


# ------------------------------------------------------------------ Checkpoint 5: Acquire & freeze corpus


@router.post("/projects/{project_id}/survey/acquire")
def acquire(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    results = survey_svc.acquire_included_pdfs(db, project_or_404(db, project_id))
    return {"attempts": results}


@router.get("/projects/{project_id}/survey/acquisitions")
def list_acquisitions(project_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    project_or_404(db, project_id)
    rows = db.query(AcquisitionAttempt).filter(AcquisitionAttempt.project_id == project_id).order_by(AcquisitionAttempt.id.desc()).all()
    return [{"id": r.id, "url": r.url, "status": r.status, "reason": r.reason, "paper_id": r.paper_id, "created_at": r.created_at.isoformat()} for r in rows]


@router.post("/projects/{project_id}/survey/corpus/freeze")
def freeze_corpus(project_id: int, body: CheckpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    wf = advance_checkpoint(db, project, "corpus_frozen", actor=user.name, rationale=body.rationale, artifact_version=1, confirmed=True, reopen=(project.workflow_state != "screening_complete"))
    return {"workflow": wf}


# ------------------------------------------------------------------ Checkpoint 6: Paper cards & spot-check


@router.post("/projects/{project_id}/survey/cards/build")
def build_cards(project_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return survey_svc.build_paper_cards(db, project_or_404(db, project_id))


@router.get("/projects/{project_id}/survey/cards")
def get_cards(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    cards = survey_svc.list_paper_cards(db, project_id)
    checked = [c for c in cards if c["spot_checked"]]
    agreed = sum(1 for c in checked if c["agreed"])
    return {"cards": cards, "spot_checked": len(checked), "agreement_rate": round(agreed / len(checked), 3) if checked else None}


@router.patch("/survey/cards/{card_id}")
def check_card(card_id: int, body: CardCheckIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    c = db.get(PaperCard, card_id)
    if not c:
        raise AppError(404, "CARD_NOT_FOUND", "Paper card not found.")
    with db_write_guard():
        c.spot_checked = True
        c.agreed = body.agreed
        c.note = body.note[:1000]
        c.updated_at = utcnow()
        db.commit()
    return {"id": c.id, "spot_checked": c.spot_checked, "agreed": c.agreed}


@router.post("/projects/{project_id}/survey/extraction/complete")
def complete_extraction_review(project_id: int, body: CheckpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    wf = advance_checkpoint(db, project, "extraction_reviewed", actor=user.name, rationale=body.rationale, artifact_version=1, confirmed=True, reopen=(project.workflow_state != "corpus_frozen"))
    return {"workflow": wf}


# ------------------------------------------------------------------ Checkpoint 7: Outline


@router.get("/projects/{project_id}/survey/outline")
def get_outline(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    o = survey_svc.ensure_outline(db, project_or_404(db, project_id))
    return {"id": o.id, "sections": o.sections, "status": o.status}


@router.put("/projects/{project_id}/survey/outline")
def update_outline(project_id: int, body: OutlineIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    o = survey_svc.ensure_outline(db, project_or_404(db, project_id))
    with db_write_guard():
        o.sections = body.sections
        o.updated_at = utcnow()
        db.commit()
    return {"id": o.id, "sections": o.sections, "status": o.status}


@router.post("/projects/{project_id}/survey/outline/approve")
def approve_outline(project_id: int, body: CheckpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    o = survey_svc.ensure_outline(db, project)
    wf = advance_checkpoint(db, project, "outline_approved", actor=user.name, rationale=body.rationale, artifact_version=1, confirmed=True, reopen=(project.workflow_state != "extraction_reviewed"))
    with db_write_guard():
        o.status = "approved"
        o.updated_at = utcnow()
        db.commit()
    return {"outline": {"id": o.id, "status": o.status, "sections": o.sections}, "workflow": wf}


# ------------------------------------------------------------------ Checkpoint 8: Synthesize & accept paragraphs


@router.post("/projects/{project_id}/survey/draft")
def draft_survey(project_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return survey_svc.draft_survey_sections(db, project_or_404(db, project_id))


@router.get("/projects/{project_id}/survey/paragraphs")
def list_paragraphs(project_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    project_or_404(db, project_id)
    rows = db.query(SurveyParagraph).filter(SurveyParagraph.project_id == project_id).order_by(SurveyParagraph.order_idx, SurveyParagraph.id).all()
    return [survey_svc.paragraph_out(p) for p in rows]


@router.patch("/survey/paragraphs/{paragraph_id}")
def act_on_paragraph(paragraph_id: int, body: ParagraphActionIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    p = db.get(SurveyParagraph, paragraph_id)
    if not p:
        raise AppError(404, "PARAGRAPH_NOT_FOUND", "Survey paragraph not found.")
    if body.action not in ("accept", "edit", "reject"):
        raise AppError(422, "INVALID_ACTION", "Action must be accept, edit, or reject.")
    with db_write_guard():
        if body.action == "accept":
            p.status = "accepted"
        elif body.action == "edit":
            if not (body.edited_text or "").strip():
                raise AppError(422, "EMPTY_TEXT", "Edited text cannot be empty.")
            p.edited_text = body.edited_text.strip()
            p.status = "edited"
        else:
            p.status = "rejected"
        p.updated_at = utcnow()
        db.commit()
    return survey_svc.paragraph_out(p)


@router.post("/projects/{project_id}/survey/accept")
def accept_survey(project_id: int, body: CheckpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return survey_svc.accept_survey_checkpoint(db, project_or_404(db, project_id), actor=user.name, rationale=body.rationale)
