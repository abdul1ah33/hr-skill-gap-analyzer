"""course catalog fields

Adds the company's course code, category and schedule to courses, for the
course recommendations.

Revision ID: e7b52c90d1f4
Revises: c4d81f2a9e57
Create Date: 2026-12-25

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e7b52c90d1f4'
down_revision: Union[str, Sequence[str], None] = 'c4d81f2a9e57'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('courses', sa.Column('code', sa.String(length=50), nullable=True))
    op.add_column('courses', sa.Column('category', sa.String(length=100), nullable=True))
    op.add_column('courses', sa.Column('start_date', sa.Date(), nullable=True))
    op.add_column('courses', sa.Column('end_date', sa.Date(), nullable=True))


def downgrade() -> None:
    for column in ('end_date', 'start_date', 'category', 'code'):
        op.drop_column('courses', column)
