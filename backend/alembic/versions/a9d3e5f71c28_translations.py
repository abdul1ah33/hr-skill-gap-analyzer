"""Arabic translations, and the language of a gap report

Revision ID: a9d3e5f71c28
Revises: f4a8c1e6b935
Create Date: 2026-12-29

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = 'a9d3e5f71c28'
down_revision: Union[str, Sequence[str], None] = 'f4a8c1e6b935'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'translations',
        sa.Column('text_hash', sa.String(64), primary_key=True),
        sa.Column('arabic', sa.Text(), nullable=False),
    )
    op.add_column('gap_reports', sa.Column('language', sa.String(2), server_default='en', nullable=False))


def downgrade() -> None:
    # Reports in Arabic would be shown as English ones
    op.execute("DELETE FROM gap_reports WHERE language <> 'en'")
    op.drop_column('gap_reports', 'language')
    op.drop_table('translations')
