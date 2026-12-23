"""Widen strategies.name to VARCHAR(255) and make backtest_configs.dataset_id nullable.

Revision ID: 003_mt5_import_support
Revises: 002_missing_indexes
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_mt5_import_support"
down_revision: Union[str, None] = "002_missing_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("strategies") as batch_op:
        batch_op.alter_column(
            "name",
            existing_type=sa.String(length=150),
            type_=sa.String(length=255),
            existing_nullable=False,
        )
    with op.batch_alter_table("backtest_configs") as batch_op:
        batch_op.alter_column(
            "dataset_id",
            existing_type=sa.Uuid(),
            nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("backtest_configs") as batch_op:
        batch_op.alter_column(
            "dataset_id",
            existing_type=sa.Uuid(),
            nullable=False,
        )
    with op.batch_alter_table("strategies") as batch_op:
        batch_op.alter_column(
            "name",
            existing_type=sa.String(length=255),
            type_=sa.String(length=150),
            existing_nullable=False,
        )
