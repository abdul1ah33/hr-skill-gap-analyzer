"""save which courses teach which soft skills

Revision ID: a7c3e9d2f514
Revises: c5d1a7e3b842
Create Date: 2026-12-31

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'a7c3e9d2f514'
down_revision: Union[str, Sequence[str], None] = 'c5d1a7e3b842'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'soft_skill_course_matches',
        sa.Column('catalog_hash', sa.String(length=64), primary_key=True),
        sa.Column('matches', postgresql.JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('soft_skill_course_matches')
