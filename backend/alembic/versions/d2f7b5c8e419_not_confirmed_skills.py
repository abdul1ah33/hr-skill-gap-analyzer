"""add NOT_CONFIRMED to profileaction

Revision ID: d2f7b5c8e419
Revises: c9e1a4d7b326
Create Date: 2026-12-28

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'd2f7b5c8e419'
down_revision: Union[str, Sequence[str], None] = 'c9e1a4d7b326'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE profileaction ADD VALUE IF NOT EXISTS 'NOT_CONFIRMED'")


def downgrade() -> None:
    # PostgreSQL can't drop an enum value, and it does no harm unused. The
    # older code doesn't know it, so results that use it become "no change".
    op.execute("UPDATE assessment_skills SET profile_action = 'NO_CHANGE' WHERE profile_action = 'NOT_CONFIRMED'")
