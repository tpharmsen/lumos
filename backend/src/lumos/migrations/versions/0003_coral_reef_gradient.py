"""predefined gradient: coral reef"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Pink, purple, blue, coral yellow.
COLORS = ["#ff2f7d", "#8a20ff", "#0050ff", "#ffb030"]


def upgrade() -> None:
    spec = {
        "name": "Coral reef",
        "stops": [
            {"color": color, "temp": None, "brightness": 70, "seconds": 120 if index else 0}
            for index, color in enumerate(COLORS)
        ],
        "loop": "pingpong",
        "ending": "hold",
        "wave_seconds": 20,
    }
    table = sa.table("gradients", sa.column("spec", sa.JSON))
    op.bulk_insert(table, [{"spec": spec}])


def downgrade() -> None:
    # It may have been edited since, so it is left in place.
    pass
