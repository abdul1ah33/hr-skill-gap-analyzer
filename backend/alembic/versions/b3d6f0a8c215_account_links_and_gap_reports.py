"""account links, login protection and saved gap reports

Revision ID: b3d6f0a8c215
Revises: e7b52c90d1f4
Create Date: 2026-12-28

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'b3d6f0a8c215'
down_revision: Union[str, Sequence[str], None] = 'e7b52c90d1f4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('failed_login_attempts', sa.Integer(), server_default='0', nullable=False))
    op.add_column('users', sa.Column('locked_until', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('password_changed_at', sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        'account_links',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('employee_id', sa.Integer(), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False),
        sa.Column('purpose', sa.String(length=10), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False, unique=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by_user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_account_links_employee_id', 'account_links', ['employee_id'])

    op.create_table(
        'gap_reports',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('employee_id', sa.Integer(), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False),
        sa.Column('job_title', sa.String(length=100), nullable=False),
        sa.Column('input_hash', sa.String(length=64), nullable=False),
        sa.Column('readiness_score', sa.Integer(), nullable=False),
        sa.Column('readiness_status', sa.String(length=30), nullable=False),
        sa.Column('skill_diff', postgresql.JSONB(), nullable=False),
        sa.Column('gap_analysis', postgresql.JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_gap_reports_employee_id', 'gap_reports', ['employee_id'])


def downgrade() -> None:
    op.drop_table('gap_reports')
    op.drop_table('account_links')
    for column in ('password_changed_at', 'locked_until', 'failed_login_attempts'):
        op.drop_column('users', column)
