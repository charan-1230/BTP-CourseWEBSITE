"""Baseline: schema created by db/init_db.sql (18 tables). Intentionally empty.

Apply to an existing database with `alembic stamp head`; never run `upgrade` to create tables.

Revision ID: 0001_baseline
Revises:
"""

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
