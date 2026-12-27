# database/migrations/versions/011_drop_mt5_password.py
"""Drop users.mt5_password: credentials are held by the gateway only

Revision ID: 011
"""

import sqlalchemy as sa
from alembic import op

revision = "011"
down_revision = "010"


def upgrade():
    op.drop_column("users", "mt5_password")


def downgrade():
    # Data cannot be restored; the column is re-added empty and nullable
    op.add_column("users", sa.Column("mt5_password", sa.Text(), nullable=True))