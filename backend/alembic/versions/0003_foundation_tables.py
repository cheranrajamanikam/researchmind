"""foundation tables: privacy gate, workflow checkpoints, llm ledger, persistent jobs, embedding versioning

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_dt = sa.DateTime(timezone=True)


def _fk(table: str) -> sa.ForeignKey:
    return sa.ForeignKey(f"{table}.id", ondelete="CASCADE")


def upgrade() -> None:
    with op.batch_alter_table("projects") as b:
        b.add_column(sa.Column("local_only", sa.Boolean, nullable=False, server_default=sa.false()))
        b.add_column(sa.Column("workflow_state", sa.String(40), nullable=False, server_default="draft_brief"))
        b.add_column(sa.Column("workflow_version", sa.Integer, nullable=False, server_default="1"))

    with op.batch_alter_table("chunks") as b:
        b.add_column(sa.Column("embedding_provider", sa.String(40), nullable=True))
        b.add_column(sa.Column("embedding_stale", sa.Boolean, nullable=False, server_default=sa.false()))

    # SQLite batch_alter_table recreates `chunks`, dropping attached FTS5 triggers; restore them.
    op.execute("DROP TRIGGER IF EXISTS chunks_au")
    op.execute("DROP TRIGGER IF EXISTS chunks_ad")
    op.execute("DROP TRIGGER IF EXISTS chunks_ai")
    op.execute(
        "CREATE TRIGGER chunks_ai AFTER INSERT ON chunks BEGIN "
        "INSERT INTO chunk_fts(rowid, text) VALUES (new.id, new.text); END"
    )
    op.execute(
        "CREATE TRIGGER chunks_ad AFTER DELETE ON chunks BEGIN "
        "INSERT INTO chunk_fts(chunk_fts, rowid, text) VALUES ('delete', old.id, old.text); END"
    )
    op.execute(
        "CREATE TRIGGER chunks_au AFTER UPDATE OF text ON chunks BEGIN "
        "INSERT INTO chunk_fts(chunk_fts, rowid, text) VALUES ('delete', old.id, old.text); "
        "INSERT INTO chunk_fts(rowid, text) VALUES (new.id, new.text); END"
    )

    with op.batch_alter_table("decisions") as b:
        b.add_column(sa.Column("checkpoint_key", sa.String(60), nullable=True))
        b.add_column(sa.Column("artifact_type", sa.String(60), nullable=True))
        b.add_column(sa.Column("artifact_version", sa.Integer, nullable=True))
        b.add_column(sa.Column("actor", sa.String(120), nullable=False, server_default="local_user"))

    op.create_table(
        "workflow_transitions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, _fk("projects"), nullable=False),
        sa.Column("from_state", sa.String(40), nullable=False),
        sa.Column("to_state", sa.String(40), nullable=False),
        sa.Column("checkpoint_key", sa.String(60), nullable=False),
        sa.Column("artifact_type", sa.String(60), nullable=False, server_default=""),
        sa.Column("artifact_version", sa.Integer, nullable=True),
        sa.Column("decision_id", sa.Integer, sa.ForeignKey("decisions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor", sa.String(120), nullable=False, server_default="local_user"),
        sa.Column("rationale", sa.Text, nullable=False, server_default=""),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_workflow_transitions_project_id", "workflow_transitions", ["project_id"])

    op.create_table(
        "llm_calls",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("model", sa.String(120), nullable=False, server_default=""),
        sa.Column("task", sa.String(60), nullable=False, server_default="general"),
        sa.Column("chunk_ids", sa.JSON, nullable=False),
        sa.Column("input_hashes", sa.JSON, nullable=False),
        sa.Column("prompt_tokens", sa.Integer, nullable=True),
        sa.Column("output_tokens", sa.Integer, nullable=True),
        sa.Column("latency_ms", sa.Integer, nullable=False, server_default="0"),
        sa.Column("status", sa.String(32), nullable=False, server_default="ok"),
        sa.Column("error_code", sa.String(60), nullable=False, server_default=""),
        sa.Column("prompt_debug", sa.Text, nullable=True),
        sa.Column("created_at", _dt, nullable=False),
    )
    op.create_index("ix_llm_calls_project_id", "llm_calls", ["project_id"])
    op.create_index("ix_llm_calls_provider", "llm_calls", ["provider"])
    op.create_index("ix_llm_calls_created_at", "llm_calls", ["created_at"])

    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=True),
        sa.Column("job_type", sa.String(60), nullable=False),
        sa.Column("title", sa.String(300), nullable=False, server_default=""),
        sa.Column("idempotency_key", sa.String(160), nullable=True),
        sa.Column("state", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Integer, nullable=False, server_default="0"),
        sa.Column("stage", sa.String(120), nullable=False, server_default="Queued"),
        sa.Column("detail", sa.Text, nullable=False, server_default=""),
        sa.Column("error", sa.Text, nullable=False, server_default=""),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("result", sa.JSON, nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("cancel_requested", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", _dt, nullable=False),
        sa.Column("updated_at", _dt, nullable=False),
    )
    op.create_index("ix_jobs_project_id", "jobs", ["project_id"])
    op.create_index("ix_jobs_state", "jobs", ["state"])
    op.create_index("ix_jobs_idempotency_key", "jobs", ["idempotency_key"])


def downgrade() -> None:
    op.drop_table("jobs")
    op.drop_table("llm_calls")
    op.drop_table("workflow_transitions")
    with op.batch_alter_table("decisions") as b:
        b.drop_column("actor")
        b.drop_column("artifact_version")
        b.drop_column("artifact_type")
        b.drop_column("checkpoint_key")
    with op.batch_alter_table("chunks") as b:
        b.drop_column("embedding_stale")
        b.drop_column("embedding_provider")
    op.execute("DROP TRIGGER IF EXISTS chunks_au")
    op.execute("DROP TRIGGER IF EXISTS chunks_ad")
    op.execute("DROP TRIGGER IF EXISTS chunks_ai")
    op.execute(
        "CREATE TRIGGER chunks_ai AFTER INSERT ON chunks BEGIN "
        "INSERT INTO chunk_fts(rowid, text) VALUES (new.id, new.text); END"
    )
    op.execute(
        "CREATE TRIGGER chunks_ad AFTER DELETE ON chunks BEGIN "
        "INSERT INTO chunk_fts(chunk_fts, rowid, text) VALUES ('delete', old.id, old.text); END"
    )
    op.execute(
        "CREATE TRIGGER chunks_au AFTER UPDATE OF text ON chunks BEGIN "
        "INSERT INTO chunk_fts(chunk_fts, rowid, text) VALUES ('delete', old.id, old.text); "
        "INSERT INTO chunk_fts(rowid, text) VALUES (new.id, new.text); END"
    )
    with op.batch_alter_table("projects") as b:
        b.drop_column("workflow_version")
        b.drop_column("workflow_state")
        b.drop_column("local_only")
