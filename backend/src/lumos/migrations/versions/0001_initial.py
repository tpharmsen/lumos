"""initial tables"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _id() -> sa.Column[int]:
    return sa.Column("id", sa.Integer, primary_key=True)


def upgrade() -> None:
    op.create_table(
        "rooms",
        _id(),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("wiz_room_id", sa.Integer),
    )
    op.create_table(
        "lamps",
        sa.Column("mac", sa.String(12), primary_key=True),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("room_id", sa.Integer, sa.ForeignKey("rooms.id")),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("ip", sa.String(45), nullable=False),
        sa.Column("model", sa.String, nullable=False),
    )
    op.create_table(
        "presets",
        _id(),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("lights", sa.JSON, nullable=False),
    )
    op.create_table("gradients", _id(), sa.Column("spec", sa.JSON, nullable=False))
    op.create_table(
        "runs",
        _id(),
        sa.Column("gradient_id", sa.Integer, nullable=False),
        sa.Column("spec", sa.JSON, nullable=False),
        sa.Column("members", sa.JSON, nullable=False),
        sa.Column("started_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "schedules",
        _id(),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.Column("last_fired", sa.String(10)),
    )


def downgrade() -> None:
    for table in ("schedules", "runs", "gradients", "presets", "lamps", "rooms"):
        op.drop_table(table)
