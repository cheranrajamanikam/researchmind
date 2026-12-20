"""Manuscript editor, authorship ledger, AI-use disclosure, exports (MD/LaTeX/BibTeX/DOCX), and pre-submission checks."""
from __future__ import annotations

import io
from collections import Counter
from typing import Any

from sqlalchemy.orm import Session

from ..db import db_write_guard
from ..models import AuthorshipLedgerEntry, ManuscriptParagraph, Paper, Project, SurveyParagraph, utcnow
from .graph import export_bibtex
from .integrity import draft_citation_audit, numeric_consistency, overclaim_review
from .llm import get_llm


def _words(text: str) -> int:
    return len((text or "").split())


def paragraph_out(p: ManuscriptParagraph) -> dict[str, Any]:
    return {
        "id": p.id,
        "project_id": p.project_id,
        "section_title": p.section_title,
        "order_idx": p.order_idx,
        "text": p.text,
        "origin": p.origin,
        "provider": p.provider,
        "model": p.model,
        "chunk_ids": list(p.chunk_ids or []),
        "source_survey_id": p.source_survey_id,
        "words": _words(p.text),
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def add_human_paragraph(db: Session, project_id: int, section_title: str, text: str) -> ManuscriptParagraph:
    cnt = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project_id).count()
    with db_write_guard():
        mp = ManuscriptParagraph(
            project_id=project_id,
            section_title=section_title.strip() or "Draft",
            order_idx=cnt,
            text=text.strip(),
            origin="human",
            provider="human",
            model="",
            chunk_ids=[],
        )
        db.add(mp)
        db.flush()
        db.add(AuthorshipLedgerEntry(
            project_id=project_id, paragraph_id=mp.id, origin="human", provider="human", model="",
            chunk_ids=[], words=_words(mp.text),
        ))
        db.commit()
    return mp


def import_accepted_survey(db: Session, project_id: int) -> int:
    """Import ONLY explicitly accepted or edited survey paragraphs (never suggested/rejected)."""
    accepted = (
        db.query(SurveyParagraph)
        .filter(SurveyParagraph.project_id == project_id, SurveyParagraph.status.in_(["accepted", "edited"]))
        .order_by(SurveyParagraph.order_idx, SurveyParagraph.id)
        .all()
    )
    existing_src = {
        r[0]
        for r in db.query(ManuscriptParagraph.source_survey_id)
        .filter(ManuscriptParagraph.project_id == project_id, ManuscriptParagraph.source_survey_id.isnot(None))
        .all()
    }
    added = 0
    cnt = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project_id).count()
    with db_write_guard():
        for sp in accepted:
            if sp.id in existing_src:
                continue
            origin = "ai_drafted_edited" if sp.status == "edited" else "ai_drafted_accepted"
            text = sp.edited_text if sp.status == "edited" and sp.edited_text else sp.draft_text
            cids = [c.get("chunk_id") for c in (sp.citations or []) if c.get("chunk_id")]
            mp = ManuscriptParagraph(
                project_id=project_id,
                section_title=sp.section_title,
                order_idx=cnt + added,
                text=text,
                origin=origin,
                provider=sp.provider or "ollama",
                model=sp.model or "",
                chunk_ids=cids,
                source_survey_id=sp.id,
            )
            db.add(mp)
            db.flush()
            db.add(AuthorshipLedgerEntry(
                project_id=project_id, paragraph_id=mp.id, origin=origin,
                provider=mp.provider, model=mp.model, chunk_ids=cids, words=_words(text),
            ))
            added += 1
        db.commit()
    return added


def ledger_summary(db: Session, project_id: int) -> dict[str, Any]:
    paras = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project_id).order_by(ManuscriptParagraph.order_idx).all()
    counts = Counter(p.origin for p in paras)
    words = Counter()
    models: set[str] = set()
    for p in paras:
        words[p.origin] += _words(p.text)
        if p.origin != "human":
            models.add(f"{p.provider}/{p.model}" if p.model else p.provider)
    return {
        "paragraphs": len(paras),
        "by_origin_paragraphs": dict(counts),
        "by_origin_words": dict(words),
        "models_used": sorted(models),
        "policy_note": "Target venue AI-use disclosure policies vary; verify the specific conference or journal guidelines before submission.",
    }


def export_disclosure_md(db: Session, project: Project) -> str:
    s = ledger_summary(db, project.id)
    models = ", ".join(s["models_used"]) or "None"
    return (
        f"# AI-Use Disclosure — {project.name}\n\n"
        f"- Total manuscript paragraphs tracked: {s['paragraphs']}\n"
        f"- Human-authored paragraphs: {s['by_origin_paragraphs'].get('human', 0)} ({s['by_origin_words'].get('human', 0)} words)\n"
        f"- AI-drafted & human-edited paragraphs: {s['by_origin_paragraphs'].get('ai_drafted_edited', 0)} ({s['by_origin_words'].get('ai_drafted_edited', 0)} words)\n"
        f"- AI-drafted & human-accepted paragraphs: {s['by_origin_paragraphs'].get('ai_drafted_accepted', 0)} ({s['by_origin_words'].get('ai_drafted_accepted', 0)} words)\n"
        f"- Models referenced: {models}\n\n"
        f"*{s['policy_note']}*\n"
    )


def export_disclosure_tex(db: Session, project: Project) -> str:
    s = ledger_summary(db, project.id)
    models = ", ".join(s["models_used"]) or "none"
    return (
        f"\\section*{{AI-Use Disclosure}}\n"
        f"This manuscript ({project.name}) contains {s['paragraphs']} tracked paragraphs: "
        f"{s['by_origin_paragraphs'].get('human', 0)} human-authored, "
        f"{s['by_origin_paragraphs'].get('ai_drafted_edited', 0)} AI-drafted and edited by the author, and "
        f"{s['by_origin_paragraphs'].get('ai_drafted_accepted', 0)} AI-drafted and explicitly accepted by the author. "
        f"Models referenced: {models}. All citations were resolved from verified source passages; "
        f"the author reviewed the resulting text. {s['policy_note']}\n"
    )


def export_manuscript_md(db: Session, project: Project) -> str:
    paras = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project.id).order_by(ManuscriptParagraph.order_idx, ManuscriptParagraph.id).all()
    lines = [f"# {project.name}", ""]
    last_sec = ""
    for p in paras:
        if p.section_title != last_sec:
            lines += [f"## {p.section_title}", ""]
            last_sec = p.section_title
        lines += [p.text, ""]
    lines += ["---", export_disclosure_md(db, project)]
    return "\n".join(lines)


def _tex_escape(s: str) -> str:
    return (s or "").replace("\\", "\\textbackslash{}").replace("&", "\\&").replace("%", "\\%").replace("$", "\\$").replace("#", "\\#").replace("_", "\\_")


def export_manuscript_tex(db: Session, project: Project, template: str = "article") -> str:
    doc_cls = template if template in ("article", "IEEEtran", "acmart") else "article"
    paras = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project.id).order_by(ManuscriptParagraph.order_idx, ManuscriptParagraph.id).all()
    lines = [
        f"\\documentclass{{{doc_cls}}}",
        f"\\title{{{_tex_escape(project.name)}}}",
        "\\begin{document}",
        "\\maketitle",
        "",
    ]
    last_sec = ""
    for p in paras:
        if p.section_title != last_sec:
            lines.append(f"\\section{{{_tex_escape(p.section_title)}}}")
            last_sec = p.section_title
        lines += [_tex_escape(p.text), ""]
    lines += [export_disclosure_tex(db, project), "\\bibliography{references}", "\\end{document}", ""]
    return "\n".join(lines)


def export_manuscript_docx(db: Session, project: Project) -> bytes:
    from docx import Document  # type: ignore[import-not-found]

    doc = Document()
    doc.add_heading(project.name, level=0)
    paras = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project.id).order_by(ManuscriptParagraph.order_idx, ManuscriptParagraph.id).all()
    last_sec = ""
    for p in paras:
        if p.section_title != last_sec:
            doc.add_heading(p.section_title, level=1)
            last_sec = p.section_title
        doc.add_paragraph(p.text)
    doc.add_heading("AI-Use Disclosure", level=1)
    doc.add_paragraph(export_disclosure_md(db, project))
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def presubmission_bundle(db: Session, project: Project) -> dict[str, Any]:
    paras = db.query(ManuscriptParagraph).filter(ManuscriptParagraph.project_id == project.id).order_by(ManuscriptParagraph.order_idx).all()
    combined = "\n\n".join(p.text for p in paras)
    papers = db.query(Paper).filter(Paper.project_id == project.id).all()
    llm = get_llm(db)
    overclaim = overclaim_review(db, project.id, combined, llm) if combined.strip() else {"findings": [], "sentences_checked": 0}
    audit = draft_citation_audit(db, project.id, combined, {}, llm) if combined.strip() else []
    numeric = [numeric_consistency(db, p) for p in papers[:10]]
    return {
        "disclaimer": "Analytical estimate, not proof. Review every finding manually before submission.",
        "word_count": _words(combined),
        "overclaim": overclaim,
        "citation_audit": audit,
        "numeric_consistency": numeric,
        "disclosure": ledger_summary(db, project.id),
    }


def export_bib(db: Session, project_id: int) -> str:
    return export_bibtex(db, project_id)
