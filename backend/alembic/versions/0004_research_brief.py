"""research brief versions and per-user taxonomy nodes

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "user_taxonomy_nodes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level", sa.String(40), nullable=False),  # domain | subfield | problem_type | modality | constraint
        sa.Column("parent_id", sa.String(80), nullable=True),
        sa.Column("node_id", sa.String(100), nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_user_taxonomy_nodes_user_id", "user_taxonomy_nodes", ["user_id"])

    op.create_table(
        "research_briefs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),  # draft | confirmed
        sa.Column("interdisciplinary", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("domains", sa.JSON, nullable=False),
        sa.Column("selections", sa.JSON, nullable=False),  # {domain_id: {subfields, problem_types, modalities, other}}
        sa.Column("constraints", sa.JSON, nullable=False),  # {target_venue, deadline, compute_budget, languages, ethics, other}
        sa.Column("skipped", sa.JSON, nullable=False),  # list of skipped field keys
        sa.Column("summary_notes", sa.Text, nullable=False, server_default=""),
        sa.Column("decision_id", sa.Integer, sa.ForeignKey("decisions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
        sa.UniqueConstraint("project_id", "version", name="uq_brief_project_version"),
    )
    op.create_index("ix_research_briefs_project_id", "research_briefs", ["project_id"])


def downgrade() -> None:
    op.drop_table("research_briefs")
    op.drop_table("user_taxonomy_nodes")
