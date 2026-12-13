"""
File Name: d6e7f8a9b0c1_add_answer_option_status.py
Description: Add status column to answer_options to support strict soft-delete without breaking existing attempt option_id references.
Created At: 2026-12-13
Created By: Tam Khang
Updated At: 2026-12-13
Updated By: Tam Khang

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
Create Date: 2026-12-13 20:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd6e7f8a9b0c1'
down_revision: Union[str, Sequence[str], None] = 'c5d6e7f8a9b0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'answer_options',
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ACTIVE'),
    )


def downgrade() -> None:
    op.drop_column('answer_options', 'status')
