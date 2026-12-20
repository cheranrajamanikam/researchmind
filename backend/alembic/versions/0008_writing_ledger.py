"""manuscript paragraphs and authorship ledger tables

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "manuscript_paragraphs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section_title", sa.String(200), nullable=False, server_default="Introduction"),
        sa.Column("order_idx", sa.Integer, nullable=False, server_default="0"),
        sa.Column("text", sa.Text, nullable=False),
        # human | ai_drafted_edited | ai_drafted_accepted
        sa.Column("origin", sa.String(32), nullable=False, server_default="human"),
        sa.Column("provider", sa.String(40), nullable=False, server_default="human"),
        sa.Column("model", sa.String(120), nullable=False, server_default=""),
        sa.Column("chunk_ids", sa.JSON, nullable=False),
        sa.Column("source_survey_id", sa.Integer, sa.ForeignKey("survey_paragraphs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_manuscript_paragraphs_project_id", "manuscript_paragraphs", ["project_id"])

    op.create_table(
        "authorship_ledger",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("paragraph_id", sa.Integer, sa.ForeignKey("manuscript_paragraphs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("origin", sa.String(32), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False, server_default="human"),
        sa.Column("model", sa.String(120), nullable=False, server_default=""),
        sa.Column("chunk_ids", sa.JSON, nullable=False),
        sa.Column("words", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_authorship_ledger_project_id", "authorship_ledger", ["project_id"])


def downgrade() -> None:
    op.drop_table("authorship_ledger")
    op.drop_table("manuscript_paragraphs")
