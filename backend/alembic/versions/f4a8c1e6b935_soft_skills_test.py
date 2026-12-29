"""soft skills part of the assessment, and the O*NET occupation of a position

Revision ID: f4a8c1e6b935
Revises: d2f7b5c8e419
Create Date: 2026-12-29

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = 'f4a8c1e6b935'
down_revision: Union[str, Sequence[str], None] = 'd2f7b5c8e419'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('positions', sa.Column('onet_code', sa.String(10), nullable=True))
    op.add_column('positions', sa.Column('onet_source', sa.String(10), nullable=True))

    # Null for assessments finished before the soft skills part existed
    op.add_column('assessments', sa.Column('soft_status', sa.String(20), nullable=True))
    op.add_column('assessments', sa.Column('soft_started_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('assessments', sa.Column('soft_expires_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('assessments', sa.Column('soft_submitted_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('assessments', sa.Column('soft_violation_count', sa.Integer(), server_default='0', nullable=False))

    op.create_table(
        'assessment_soft_questions',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('assessment_id', sa.Integer(), sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('construct_id', sa.String(40), nullable=False),
        sa.Column('item_id', sa.String(20), nullable=False),
        sa.Column('display_order', sa.Integer(), nullable=False),
        sa.Column('option_order', postgresql.JSONB(), nullable=False),
        sa.Column('ranking', postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('answered_at', sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint('assessment_id', 'display_order'),
        sa.UniqueConstraint('assessment_id', 'item_id'),
    )
    op.create_table(
        'soft_skill_results',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('employee_id', sa.Integer(), sa.ForeignKey('employees.id', ondelete='CASCADE'), nullable=False),
        sa.Column('assessment_id', sa.Integer(), sa.ForeignKey('assessments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('construct_id', sa.String(40), nullable=False),
        sa.Column('level', sa.String(20), nullable=True),
        sa.Column('mean_score', sa.Float(), nullable=False),
        sa.Column('patterns', postgresql.JSONB(), nullable=False),
        sa.Column('scoring_version', sa.String(30), nullable=False),
        sa.Column('assessed_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('assessment_id', 'construct_id'),
    )
    op.create_index('ix_soft_skill_results_employee_id', 'soft_skill_results', ['employee_id'])


def downgrade() -> None:
    op.drop_table('soft_skill_results')
    op.drop_table('assessment_soft_questions')
    for column in ('soft_violation_count', 'soft_submitted_at', 'soft_expires_at', 'soft_started_at', 'soft_status'):
        op.drop_column('assessments', column)
    op.drop_column('positions', 'onet_source')
    op.drop_column('positions', 'onet_code')
