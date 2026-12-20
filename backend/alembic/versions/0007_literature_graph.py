"""literature graph tables: clusters, citation edges, concept edges

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "graph_clusters",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cluster_idx", sa.Integer, nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("color", sa.String(24), nullable=False, server_default="#2f6f68"),
        sa.Column("paper_ids", sa.JSON, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_graph_clusters_project_id", "graph_clusters", ["project_id"])

    op.create_table(
        "graph_edges",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("layer", sa.String(24), nullable=False),  # citation | concept | semantic
        sa.Column("source_id", sa.String(120), nullable=False),
        sa.Column("target_id", sa.String(120), nullable=False),
        sa.Column("relation", sa.String(120), nullable=False, server_default=""),
        sa.Column("paper_id", sa.Integer, sa.ForeignKey("papers.id", ondelete="CASCADE"), nullable=True),
        sa.Column("page", sa.Integer, nullable=True),
        sa.Column("quote", sa.Text, nullable=False, server_default=""),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_graph_edges_project_id", "graph_edges", ["project_id"])
    op.create_index("ix_graph_edges_layer", "graph_edges", ["layer"])


def downgrade() -> None:
    op.drop_table("graph_edges")
    op.drop_table("graph_clusters")
