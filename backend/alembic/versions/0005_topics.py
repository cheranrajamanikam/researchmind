"""topic candidates and user-weighted comparison criteria

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "topic_candidates",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("framing", sa.Text, nullable=False, server_default=""),
        sa.Column("existing_work", sa.Text, nullable=False, server_default=""),
        sa.Column("open_gap", sa.Text, nullable=False, server_default=""),
        sa.Column("evidence", sa.JSON, nullable=False),
        sa.Column("evidence_status", sa.String(32), nullable=False, server_default="insufficient evidence"),
        sa.Column("feasibility", sa.JSON, nullable=False),
        sa.Column("risks", sa.JSON, nullable=False),
        sa.Column("user_scores", sa.JSON, nullable=False),  # {criterion_id: numeric}
        sa.Column("prior_work_summary", sa.JSON, nullable=False),
        # candidate | pinned | merged | rejected | selected
        sa.Column("status", sa.String(24), nullable=False, server_default="candidate"),
        sa.Column("rejection_reason", sa.Text, nullable=False, server_default=""),
        sa.Column("norm_key", sa.String(200), nullable=False, server_default=""),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_topic_candidates_project_id", "topic_candidates", ["project_id"])
    op.create_index("ix_topic_candidates_status", "topic_candidates", ["status"])

    op.create_table(
        "topic_criteria",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_topic_criteria_project_id", "topic_criteria", ["project_id"])


def downgrade() -> None:
    op.drop_table("topic_criteria")
    op.drop_table("topic_candidates")
