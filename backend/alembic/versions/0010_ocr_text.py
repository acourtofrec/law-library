"""OCR text path on user documents

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-02 21:40:00
"""
import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("user_documents", sa.Column("ocr_text_path", sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column("user_documents", "ocr_text_path")
