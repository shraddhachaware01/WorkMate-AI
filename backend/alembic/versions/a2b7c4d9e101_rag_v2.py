"""RAG v2: chunks table, document versions and categories, token details

Revision ID: a2b7c4d9e101
"""
import sqlalchemy as sa
from alembic import op

revision = "a2b7c4d9e101"
down_revision = "08dfe1928dd2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sqlite = op.get_bind().dialect.name == "sqlite"
    # the old UNIQUE(title) was unnamed; SQLite and PostgreSQL name it differently
    naming = {"uq": "uq_%(table_name)s_%(column_0_name)s"}
    with op.batch_alter_table("documents", naming_convention=naming) as t:
        t.drop_constraint("uq_documents_title" if sqlite else "documents_title_key", type_="unique")
        t.add_column(sa.Column("category", sa.String(40), nullable=False, server_default="General"))
        t.add_column(sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
        t.add_column(sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
        t.add_column(sa.Column("uploaded_by", sa.Integer(), nullable=True))
        t.create_foreign_key("fk_documents_uploaded_by", "users", ["uploaded_by"], ["id"])
        t.create_unique_constraint("uq_documents_title_version", ["title", "version"])
        t.create_index("ix_documents_title", ["title"])
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("document_id", sa.Integer(), sa.ForeignKey("documents.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(160), nullable=False),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("text", sa.Text(), nullable=False))
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    with op.batch_alter_table("agent_executions") as t:
        t.add_column(sa.Column("prompt_tokens", sa.Integer(), nullable=True))
        t.add_column(sa.Column("completion_tokens", sa.Integer(), nullable=True))
        t.add_column(sa.Column("model", sa.String(80), nullable=True))


def downgrade() -> None:
    raise NotImplementedError("Restore a database backup to go back to v0.1")
