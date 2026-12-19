"""Add indexes declared on the models but missing from the initial schema.

Revision ID: 002_missing_indexes
Revises: 001_initial_schema
"""

from typing import Sequence, Union

from alembic import op

revision: str = "002_missing_indexes"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEXES = [
    ("ix_historical_datasets_start_date", "historical_datasets", ["start_date"]),
    ("ix_historical_datasets_end_date", "historical_datasets", ["end_date"]),
    ("ix_historical_datasets_timeframe", "historical_datasets", ["timeframe"]),
    ("ix_simulation_results_result_type", "simulation_results", ["result_type"]),
    ("ix_trades_entry_time", "trades", ["entry_time"]),
    ("ix_trades_exit_time", "trades", ["exit_time"]),
]


def upgrade() -> None:
    for name, table, cols in INDEXES:
        op.create_index(name, table, cols)


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
