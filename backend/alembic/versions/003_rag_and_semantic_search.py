"""Add medical_knowledge table and doctors.profile_embedding for RAG and semantic search.

Revision ID: 003_rag_and_semantic_search
Revises: 002_widen_doctor_photo_url
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "003_rag_and_semantic_search"
down_revision: Union[str, None] = "002_widen_doctor_photo_url"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_pgvector(conn) -> bool:
    row = conn.execute(
        sa.text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
    ).first()
    return row is not None


def upgrade() -> None:
    conn = op.get_bind()
    use_vector = _has_pgvector(conn)

    if use_vector:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute(
            """
            CREATE TABLE IF NOT EXISTS medical_knowledge (
                id SERIAL PRIMARY KEY,
                content TEXT NOT NULL,
                embedding vector(1536),
                source TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_medical_knowledge_embedding
            ON medical_knowledge USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)
            """
        )
        op.execute("ALTER TABLE doctors ADD COLUMN IF NOT EXISTS profile_embedding vector(1536)")
        op.execute(
            """
            CREATE INDEX IF NOT EXISTS ix_doctors_profile_embedding
            ON doctors USING ivfflat (profile_embedding vector_cosine_ops) WITH (lists = 10)
            """
        )
    else:
        op.create_table(
            "medical_knowledge",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
            sa.Column("source", sa.Text(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_medical_knowledge_id"), "medical_knowledge", ["id"], unique=False)
        op.add_column(
            "doctors",
            sa.Column("profile_embedding", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_doctors_profile_embedding")
    op.drop_column("doctors", "profile_embedding")
    op.execute("DROP INDEX IF EXISTS ix_medical_knowledge_embedding")
    op.drop_table("medical_knowledge")
