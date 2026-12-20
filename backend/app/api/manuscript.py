"""Manuscript writing, authorship ledger, AI-use disclosure, exports, and pre-submission check routes."""
from __future__ import annotations

import io
from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..db import db_write_guard, get_db
from ..models import AuthorshipLedgerEntry, ManuscriptParagraph, utcnow
from ..security import current_user
from ..services import manuscript as ms_svc
from ..services.errors import AppError
from ..services.integrity import draft_citation_audit
from ..services.llm import get_llm
from .deps import project_or_404

router = APIRouter(tags=["manuscript"], dependencies=[Depends(current_user)])


class ParagraphIn(BaseModel):
    section_title: str = Field(default="Introduction", max_length=200)
    text: str = Field(min_length=1, max_length=20000)


class ParagraphPatchIn(BaseModel):
    section_title: str | None = Field(default=None, max_length=200)
    text: str | None = Field(default=None, min_length=1, max_length=20000)


@router.get("/projects/{project_id}/manuscript")
def get_manuscript(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    rows = (
        db.query(ManuscriptParagraph)
        .filter(ManuscriptParagraph.project_id == project_id)
        .order_by(ManuscriptParagraph.order_idx, ManuscriptParagraph.id)
        .all()
    )
    return {
        "paragraphs": [ms_svc.paragraph_out(p) for p in rows],
        "ledger": ms_svc.ledger_summary(db, project_id),
    }


@router.post("/projects/{project_id}/manuscript/paragraphs", status_code=201)
def create_paragraph(project_id: int, body: ParagraphIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    return ms_svc.paragraph_out(ms_svc.add_human_paragraph(db, project_id, body.section_title, body.text))


@router.patch("/manuscript/paragraphs/{paragraph_id}")
def update_paragraph(paragraph_id: int, body: ParagraphPatchIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    p = db.get(ManuscriptParagraph, paragraph_id)
    if not p:
        raise AppError(404, "PARAGRAPH_NOT_FOUND", "Manuscript paragraph not found.")
    with db_write_guard():
        if body.section_title is not None:
            p.section_title = body.section_title.strip() or p.section_title
        if body.text is not None:
            p.text = body.text.strip()
            if p.origin == "ai_drafted_accepted":
                p.origin = "ai_drafted_edited"
            db.add(AuthorshipLedgerEntry(
                project_id=p.project_id, paragraph_id=p.id, origin=p.origin,
                provider=p.provider, model=p.model, chunk_ids=p.chunk_ids or [], words=len(p.text.split()),
            ))
        p.updated_at = utcnow()
        db.commit()
    return ms_svc.paragraph_out(p)


@router.delete("/manuscript/paragraphs/{paragraph_id}", status_code=204)
def delete_paragraph(paragraph_id: int, db: Session = Depends(get_db)) -> None:
    p = db.get(ManuscriptParagraph, paragraph_id)
    if p:
        with db_write_guard():
            db.delete(p)
            db.commit()


@router.post("/projects/{project_id}/manuscript/import-survey")
def import_survey(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    added = ms_svc.import_accepted_survey(db, project_id)
    return {"imported": added, "ledger": ms_svc.ledger_summary(db, project_id)}


@router.get("/projects/{project_id}/disclosure.md", response_class=PlainTextResponse)
def disclosure_md(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    return PlainTextResponse(ms_svc.export_disclosure_md(db, project_or_404(db, project_id)), media_type="text/markdown")


@router.get("/projects/{project_id}/disclosure.tex", response_class=PlainTextResponse)
def disclosure_tex(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    return PlainTextResponse(ms_svc.export_disclosure_tex(db, project_or_404(db, project_id)), media_type="application/x-tex")


@router.get("/projects/{project_id}/export.md", response_class=PlainTextResponse)
def export_md(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    return PlainTextResponse(ms_svc.export_manuscript_md(db, project_or_404(db, project_id)), media_type="text/markdown")


@router.get("/projects/{project_id}/export.tex", response_class=PlainTextResponse)
def export_tex(project_id: int, template: str = "article", db: Session = Depends(get_db)) -> PlainTextResponse:
    return PlainTextResponse(ms_svc.export_manuscript_tex(db, project_or_404(db, project_id), template=template), media_type="application/x-tex")


@router.get("/projects/{project_id}/export.bib", response_class=PlainTextResponse)
def export_bib(project_id: int, db: Session = Depends(get_db)) -> PlainTextResponse:
    project_or_404(db, project_id)
    return PlainTextResponse(ms_svc.export_bib(db, project_id), media_type="application/x-bibtex")


@router.get("/projects/{project_id}/export.docx")
def export_docx(project_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    project = project_or_404(db, project_id)
    try:
        blob = ms_svc.export_manuscript_docx(db, project)
    except ImportError as e:
        raise AppError(503, "EXTRA_MISSING", "DOCX export requires optional 'python-docx'.", hint="pip install -r backend/requirements-extras.txt") from e
    return StreamingResponse(
        io.BytesIO(blob),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="manuscript-{project.id}.docx"'},
    )


@router.get("/projects/{project_id}/presubmission")
def presubmission(project_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    return ms_svc.presubmission_bundle(db, project_or_404(db, project_id))


@router.post("/projects/{project_id}/draft-check")
async def draft_check(project_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)) -> dict[str, Any]:
    project_or_404(db, project_id)
    name = (file.filename or "").lower()
    raw = await file.read()
    if name.endswith(".docx"):
        try:
            from docx import Document  # type: ignore[import-not-found]

            doc = Document(io.BytesIO(raw))
            text = "\n".join(p.text for p in doc.paragraphs)
        except ImportError as e:
            raise AppError(503, "EXTRA_MISSING", "DOCX draft checking requires optional 'python-docx'.") from e
    elif name.endswith((".md", ".tex", ".txt")):
        text = raw.decode("utf-8", errors="replace")
    else:
        raise AppError(422, "UNSUPPORTED_FORMAT", "Upload a .md, .tex, .txt, or .docx draft.")
    audit = draft_citation_audit(db, project_id, text[:20000], {}, get_llm(db))
    return {
        "filename": file.filename,
        "words": len(text.split()),
        "citations_checked": len(audit),
        "findings": audit,
        "disclaimer": "Analytical estimate, not proof. Check every passage manually.",
    }
