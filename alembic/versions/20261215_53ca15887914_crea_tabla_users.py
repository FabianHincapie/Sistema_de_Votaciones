"""crea tabla users

Revision ID: 53ca15887914
Revises: f099faaf11a2
Create Date: 2026-12-15 03:04:11.878606

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '53ca15887914'
down_revision: Union[str, None] = 'f099faaf11a2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('username', sa.String(length=50), nullable=False),
    sa.Column('hashed_password', sa.String(length=255), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('username')
    )


def downgrade() -> None:
    op.drop_table('users')
