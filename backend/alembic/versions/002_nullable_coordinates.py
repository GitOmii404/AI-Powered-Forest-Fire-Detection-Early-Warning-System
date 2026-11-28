"""Allow nullable x and y display coordinates

Revision ID: 002_nullable_coordinates
Revises: 001_initial
Create Date: 2026-10-29 14:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '002_nullable_coordinates'
down_revision: Union[str, None] = '001_initial'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('nodes') as batch_op:
        batch_op.alter_column('x', existing_type=sa.Float(), nullable=True, existing_server_default='0.0')
        batch_op.alter_column('y', existing_type=sa.Float(), nullable=True, existing_server_default='0.0')


def downgrade() -> None:
    with op.batch_alter_table('nodes') as batch_op:
        batch_op.alter_column('x', existing_type=sa.Float(), nullable=False, existing_server_default='0.0')
        batch_op.alter_column('y', existing_type=sa.Float(), nullable=False, existing_server_default='0.0')

