"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-06-15
"""

from __future__ import annotations

from alembic import op

from stayquery.models import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
