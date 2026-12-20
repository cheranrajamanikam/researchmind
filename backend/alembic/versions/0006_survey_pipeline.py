"""survey pipeline tables: search plans, screening, acquisition, paper cards, outlines, paragraphs

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "search_plans",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("queries", sa.JSON, nullable=False),
        sa.Column("sources", sa.JSON, nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),  # draft | approved | executed
        sa.Column("receipt_id", sa.Integer, sa.ForeignKey("search_receipts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_search_plans_project_id", "search_plans", ["project_id"])

    op.create_table(
        "screening_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("authors", sa.String(500), nullable=False, server_default=""),
        sa.Column("year", sa.Integer, nullable=True),
        sa.Column("doi", sa.String(200), nullable=False, server_default=""),
        sa.Column("url", sa.String(600), nullable=False, server_default=""),
        sa.Column("oa_pdf_url", sa.String(600), nullable=False, server_default=""),
        sa.Column("source", sa.String(60), nullable=False, server_default=""),
        sa.Column("abstract", sa.Text, nullable=False, server_default=""),
        sa.Column("paper_id", sa.Integer, nullable=True),
        sa.Column("ai_suggestion", sa.String(16), nullable=False, server_default="maybe"),  # include | exclude | maybe
        sa.Column("ai_reason_quote", sa.Text, nullable=False, server_default=""),
        sa.Column("decision", sa.String(16), nullable=False, server_default="pending"),  # pending | include | exclude | maybe
        sa.Column("exclude_reason", sa.String(200), nullable=False, server_default=""),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_screening_items_project_id", "screening_items", ["project_id"])

    op.create_table(
        "acquisition_attempts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("screening_item_id", sa.Integer, sa.ForeignKey("screening_items.id", ondelete="SET NULL"), nullable=True),
        sa.Column("url", sa.String(600), nullable=False, server_default=""),
        sa.Column("status", sa.String(24), nullable=False),  # downloaded | failed | blocked_ssrf | skipped
        sa.Column("reason", sa.Text, nullable=False, server_default=""),
        sa.Column("paper_id", sa.Integer, nullable=True),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_acquisition_attempts_project_id", "acquisition_attempts", ["project_id"])

    op.create_table(
        "paper_cards",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("paper_id", sa.Integer, sa.ForeignKey("papers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fields", sa.JSON, nullable=False),  # {problem, method, data, results, limitations, future_work}
        sa.Column("spot_checked", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("agreed", sa.Boolean, nullable=True),
        sa.Column("note", sa.Text, nullable=False, server_default=""),
        sa.Column("updated_at", _dt, nullable=False),
        sa.UniqueConstraint("project_id", "paper_id", name="uq_paper_card_proj_paper"),
    )
    op.create_index("ix_paper_cards_project_id", "paper_cards", ["project_id"])

    op.create_table(
        "survey_outlines",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sections", sa.JSON, nullable=False),  # [{id, title, notes}]
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),  # draft | approved
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_survey_outlines_project_id", "survey_outlines", ["project_id"])

    op.create_table(
        "survey_paragraphs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("section_id", sa.String(80), nullable=False),
        sa.Column("section_title", sa.String(200), nullable=False),
        sa.Column("order_idx", sa.Integer, nullable=False, server_default="0"),
        sa.Column("draft_text", sa.Text, nullable=False),
        sa.Column("edited_text", sa.Text, nullable=True),
        sa.Column("citations", sa.JSON, nullable=False),
        sa.Column("unsupported_flags", sa.JSON, nullable=False),
        sa.Column("provider", sa.String(40), nullable=False, server_default="ollama"),
        sa.Column("model", sa.String(120), nullable=False, server_default=""),
        # suggested | accepted | edited | rejected
        sa.Column("status", sa.String(24), nullable=False, server_default="suggested"),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_survey_paragraphs_project_id", "survey_paragraphs", ["project_id"])


def downgrade() -> None:
    op.drop_table("survey_paragraphs")
    op.drop_table("survey_outlines")
    op.drop_table("paper_cards")
    op.drop_table("acquisition_attempts")
    op.drop_table("screening_items")
    op.drop_table("search_plans")
