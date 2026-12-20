"""Human-in-control workflow state machine with 8 explicit checkpoints."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ...db import db_write_guard
from ...models import Decision, Project, WorkflowTransition, utcnow
from ..errors import AppError


@dataclass(frozen=True)
class CheckpointDef:
    key: str
    order: int
    label: str
    from_state: str
    to_state: str
    artifact_type: str
    description: str


CHECKPOINTS: tuple[CheckpointDef, ...] = (
    CheckpointDef(
        "brief_confirmed", 1, "Confirm Research Brief",
        "draft_brief", "brief_confirmed", "research_brief",
        "Approve the domain selections, scope, and constraints before generating topic candidates.",
    ),
    CheckpointDef(
        "topic_selected", 2, "Select Topic",
        "brief_confirmed", "topic_selected", "topic_candidate",
        "Choose a research topic with written rationale to unlock search planning.",
    ),
    CheckpointDef(
        "search_plan_approved", 3, "Approve Search Plan",
        "topic_selected", "search_plan_approved", "search_plan",
        "Review and approve the queries and sources before running literature discovery.",
    ),
    CheckpointDef(
        "screening_complete", 4, "Complete Screening",
        "search_plan_approved", "screening_complete", "screening_set",
        "Confirm include/exclude decisions for screened papers before acquiring PDFs.",
    ),
    CheckpointDef(
        "corpus_frozen", 5, "Freeze Corpus",
        "screening_complete", "corpus_frozen", "corpus",
        "Lock the set of acquired/uploaded PDFs used for structured extraction.",
    ),
    CheckpointDef(
        "extraction_reviewed", 6, "Review Extractions",
        "corpus_frozen", "extraction_reviewed", "paper_cards",
        "Spot-check extracted paper cards and record agreement before outlining the survey.",
    ),
    CheckpointDef(
        "outline_approved", 7, "Approve Survey Outline",
        "extraction_reviewed", "outline_approved", "survey_outline",
        "Edit and confirm the thematic outline before drafting survey sections.",
    ),
    CheckpointDef(
        "survey_accepted", 8, "Accept Survey Paragraphs",
        "outline_approved", "survey_accepted", "survey_draft",
        "Accept/edit/reject each drafted paragraph; only accepted text enters the manuscript.",
    ),
)

CHECKPOINT_BY_KEY: dict[str, CheckpointDef] = {c.key: c for c in CHECKPOINTS}
STATES: tuple[str, ...] = ("draft_brief",) + tuple(c.to_state for c in CHECKPOINTS)
STATE_INDEX: dict[str, int] = {s: i for i, s in enumerate(STATES)}


def next_checkpoint(state: str) -> CheckpointDef | None:
    for cp in CHECKPOINTS:
        if cp.from_state == state:
            return cp
    return None


def get_workflow(db: Session, project: Project) -> dict[str, Any]:
    transitions = (
        db.query(WorkflowTransition)
        .filter(WorkflowTransition.project_id == project.id)
        .order_by(WorkflowTransition.id.asc())
        .all()
    )
    by_cp: dict[str, WorkflowTransition] = {}
    for t in transitions:
        by_cp[t.checkpoint_key] = t
    cur_idx = STATE_INDEX.get(project.workflow_state, 0)
    nxt = next_checkpoint(project.workflow_state)
    return {
        "project_id": project.id,
        "state": project.workflow_state,
        "version": project.workflow_version,
        "next_checkpoint": nxt.key if nxt else None,
        "checkpoints": [
            {
                "key": cp.key,
                "order": cp.order,
                "label": cp.label,
                "description": cp.description,
                "artifact_type": cp.artifact_type,
                "from_state": cp.from_state,
                "to_state": cp.to_state,
                "status": (
                    "completed" if cur_idx >= STATE_INDEX[cp.to_state]
                    else ("available" if project.workflow_state == cp.from_state else "locked")
                ),
                "decision_id": by_cp[cp.key].decision_id if cp.key in by_cp else None,
                "completed_at": by_cp[cp.key].created_at.isoformat() if cp.key in by_cp else None,
                "actor": by_cp[cp.key].actor if cp.key in by_cp else None,
                "artifact_version": by_cp[cp.key].artifact_version if cp.key in by_cp else None,
                "rationale": by_cp[cp.key].rationale if cp.key in by_cp else "",
            }
            for cp in CHECKPOINTS
        ],
        "transitions": [
            {
                "id": t.id,
                "from_state": t.from_state,
                "to_state": t.to_state,
                "checkpoint_key": t.checkpoint_key,
                "artifact_type": t.artifact_type,
                "artifact_version": t.artifact_version,
                "decision_id": t.decision_id,
                "actor": t.actor,
                "rationale": t.rationale,
                "created_at": t.created_at.isoformat(),
            }
            for t in transitions
        ],
    }


def advance_checkpoint(
    db: Session,
    project: Project,
    checkpoint_key: str,
    *,
    actor: str,
    rationale: str,
    artifact_version: int = 1,
    confirmed: bool = True,
    evidence: list[dict[str, Any]] | None = None,
    reopen: bool = False,
) -> dict[str, Any]:
    cp = CHECKPOINT_BY_KEY.get(checkpoint_key)
    if cp is None:
        raise AppError(404, "UNKNOWN_CHECKPOINT", f"Unknown checkpoint '{checkpoint_key}'.", hint="Refresh the workflow view.")
    if not confirmed:
        raise AppError(
            422,
            "CONFIRMATION_REQUIRED",
            "Explicit user confirmation is required to pass a checkpoint.",
            hint="Tick the confirmation box and provide your rationale.",
        )
    cleaned_rationale = (rationale or "").strip()
    if len(cleaned_rationale) < 5:
        raise AppError(
            422,
            "RATIONALE_REQUIRED",
            "A short written rationale (at least 5 characters) is required for the Decision Log.",
            hint="Explain why you are approving this step.",
        )

    cur_state = project.workflow_state or "draft_brief"
    cur_idx = STATE_INDEX.get(cur_state, 0)
    target_from_idx = STATE_INDEX[cp.from_state]

    if cur_state != cp.from_state:
        if reopen and cur_idx >= target_from_idx:
            # Explicit re-approval of an already passed checkpoint keeps the project at its current or later state.
            pass
        else:
            nxt = next_checkpoint(cur_state)
            hint = f"Complete checkpoint '{nxt.key}' first." if nxt else "All checkpoints are already completed."
            raise AppError(
                409,
                "ILLEGAL_TRANSITION",
                f"Cannot advance '{checkpoint_key}' while project is in state '{cur_state}'.",
                hint=hint,
                extra={"current_state": cur_state, "required_state": cp.from_state, "checkpoint_key": checkpoint_key},
            )

    with db_write_guard():
        decision = Decision(
            project_id=project.id,
            title=f"Checkpoint {cp.order}: {cp.label}",
            rationale=cleaned_rationale,
            evidence=evidence or [],
            checkpoint_key=cp.key,
            artifact_type=cp.artifact_type,
            artifact_version=artifact_version,
            actor=actor or "local_user",
        )
        db.add(decision)
        db.flush()

        new_state = cp.to_state if cur_state == cp.from_state else cur_state
        tr = WorkflowTransition(
            project_id=project.id,
            from_state=cur_state,
            to_state=new_state,
            checkpoint_key=cp.key,
            artifact_type=cp.artifact_type,
            artifact_version=artifact_version,
            decision_id=decision.id,
            actor=actor or "local_user",
            rationale=cleaned_rationale,
            created_at=utcnow(),
        )
        db.add(tr)
        project.workflow_state = new_state
        project.workflow_version = (project.workflow_version or 1) + 1
        project.updated_at = utcnow()
        db.commit()
    return get_workflow(db, project)


def require_state(project: Project, min_state: str, action: str = "this action") -> None:
    cur_idx = STATE_INDEX.get(project.workflow_state or "draft_brief", 0)
    req_idx = STATE_INDEX.get(min_state, 0)
    if cur_idx < req_idx:
        raise AppError(
            409,
            "CHECKPOINT_REQUIRED",
            f"Checkpoint '{min_state}' must be completed before {action}.",
            hint="Open the workflow stepper and explicitly confirm the required checkpoint.",
            extra={"current_state": project.workflow_state, "required_state": min_state},
        )
