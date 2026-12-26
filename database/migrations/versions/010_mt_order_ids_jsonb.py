# tnp/database/migrations/versions/010_mt_order_ids_jsonb.py
"""mt_order_ids: json -> jsonb

Revision ID: 010
"""

from alembic import op

revision = "010"
down_revision = "009"


def upgrade():
    # The default '[]'::json cannot be converted automatically, so drop it first
    op.execute("ALTER TABLE trades ALTER COLUMN mt_order_ids DROP DEFAULT")
    op.execute(
        "ALTER TABLE trades ALTER COLUMN mt_order_ids "
        "TYPE jsonb USING mt_order_ids::jsonb"
    )
    op.execute("ALTER TABLE trades ALTER COLUMN mt_order_ids SET DEFAULT '[]'::jsonb")


def downgrade():
    op.execute("ALTER TABLE trades ALTER COLUMN mt_order_ids DROP DEFAULT")
    op.execute(
        "ALTER TABLE trades ALTER COLUMN mt_order_ids "
        "TYPE json USING mt_order_ids::json"
    )
    op.execute("ALTER TABLE trades ALTER COLUMN mt_order_ids SET DEFAULT '[]'::json")