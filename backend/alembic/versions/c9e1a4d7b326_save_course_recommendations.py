"""save course recommendations with the gap report

Revision ID: c9e1a4d7b326
Revises: b3d6f0a8c215
Create Date: 2026-12-28

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'c9e1a4d7b326'
down_revision: Union[str, Sequence[str], None] = 'b3d6f0a8c215'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('gap_reports', sa.Column('courses', postgresql.JSONB(), nullable=True))
    op.add_column('gap_reports', sa.Column('courses_hash', sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column('gap_reports', 'courses_hash')
    op.drop_column('gap_reports', 'courses')
