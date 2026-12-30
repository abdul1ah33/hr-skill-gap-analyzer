"""Critical skills of a position

Revision ID: c5d1a7e3b842
Revises: b8e4c2f6a913
Create Date: 2026-12-30

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'c5d1a7e3b842'
down_revision: Union[str, Sequence[str], None] = 'b8e4c2f6a913'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('position_skills', sa.Column('is_critical', sa.Boolean(), server_default='false', nullable=False))
    op.create_check_constraint(
        'ck_position_skills_critical_is_essential', 'position_skills', 'is_essential OR NOT is_critical',
    )


def downgrade() -> None:
    op.drop_constraint('ck_position_skills_critical_is_essential', 'position_skills', type_='check')
    op.drop_column('position_skills', 'is_critical')
