"""switch kb embeddings to Gemini Embedding 2

Revision ID: 0002_gemini_embedding_2
Revises: 0001_initial
Create Date: 2026-06-01
"""
from alembic import op

revision = "0002_gemini_embedding_2"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM kb_chunks")
    op.execute("ALTER TABLE kb_chunks ALTER COLUMN embedding TYPE vector(3072)")


def downgrade() -> None:
    op.execute("DELETE FROM kb_chunks")
    op.execute("ALTER TABLE kb_chunks ALTER COLUMN embedding TYPE vector(1024)")
