"""Taxonomy and Research Brief wizard API routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ResearchBrief, User
from ..security import current_user
from ..services import brief as brief_svc
from ..services.errors import AppError
from .deps import project_or_404

router = APIRouter(tags=["brief"], dependencies=[Depends(current_user)])


class TaxonomyNodeIn(BaseModel):
    level: str
    label: str = Field(min_length=1, max_length=200)
    parent_id: str | None = Field(default=None, max_length=80)


class BriefSaveIn(BaseModel):
    domains: list[str] = Field(default_factory=list, max_length=12)
    selections: dict[str, Any] = Field(default_factory=dict)
    constraints: dict[str, Any] = Field(default_factory=dict)
    skipped: list[str] = Field(default_factory=list, max_length=40)
    summary_notes: str = Field(default="", max_length=4000)
    base_version: int | None = None
    new_version: bool = False


class BriefConfirmIn(BaseModel):
    rationale: str = Field(min_length=5, max_length=4000)
    version: int | None = None


class BriefSuggestIn(BaseModel):
    level: str = Field(min_length=1, max_length=40)
    context: dict[str, Any] = Field(default_factory=dict)


@router.get("/taxonomy")
def read_taxonomy(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return brief_svc.get_merged_taxonomy(db, user.id)


@router.post("/taxonomy/nodes", status_code=201)
def create_taxonomy_node(body: TaxonomyNodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    return brief_svc.add_user_node(db, user.id, body.level, body.label, body.parent_id)


@router.get("/projects/{project_id}/brief")
def get_brief(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    b = brief_svc.latest_brief(db, project_id)
    if not b:
        return {"exists": False, "brief": None}
    return {"exists": True, "brief": brief_svc.brief_out(b)}


@router.post("/projects/{project_id}/brief")
def save_brief(project_id: int, body: BriefSaveIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    b = brief_svc.save_brief(
        db,
        project,
        domains=body.domains,
        selections=body.selections,
        constraints=body.constraints,
        skipped=body.skipped,
        summary_notes=body.summary_notes,
        base_version=body.base_version,
        new_version=body.new_version,
    )
    return {"brief": brief_svc.brief_out(b)}


@router.get("/projects/{project_id}/brief/versions")
def list_brief_versions(project_id: int, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    project_or_404(db, project_id)
    rows = (
        db.query(ResearchBrief)
        .filter(ResearchBrief.project_id == project_id)
        .order_by(ResearchBrief.version.desc())
        .all()
    )
    return [brief_svc.brief_out(r) for r in rows]


@router.get("/projects/{project_id}/brief/diff")
def diff_brief_versions(project_id: int, v1: int, v2: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    a = db.query(ResearchBrief).filter(ResearchBrief.project_id == project_id, ResearchBrief.version == v1).first()
    b = db.query(ResearchBrief).filter(ResearchBrief.project_id == project_id, ResearchBrief.version == v2).first()
    if not a or not b:
        raise AppError(404, "BRIEF_VERSION_NOT_FOUND", "One or both brief versions were not found.")
    return brief_svc.diff_briefs(a, b)


@router.post("/projects/{project_id}/brief/suggest")
def suggest_brief_options(project_id: int, body: BriefSuggestIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    return brief_svc.suggest_options(db, project_id, body.level, body.context)


@router.post("/projects/{project_id}/brief/confirm")
def confirm_brief(
    project_id: int,
    body: BriefConfirmIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    project = project_or_404(db, project_id)
    return brief_svc.confirm_brief(db, project, actor=user.name, rationale=body.rationale, version=body.version)
