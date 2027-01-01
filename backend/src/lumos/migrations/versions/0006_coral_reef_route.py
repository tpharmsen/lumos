"""coral reef: no whitish blend, and time on yellow

Blue to yellow passes through near white, so yellow now only borders on pink.
A gradient that was edited is left as it is.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

PINK, PURPLE, BLUE, YELLOW = "#ff2f7d", "#8a20ff", "#0050ff", "#ffb030"


def upgrade() -> None:
    connection = op.get_bind()
    table = sa.table("gradients", sa.column("id", sa.Integer), sa.column("spec", sa.JSON))
    for key, spec in connection.execute(sa.select(table.c.id, table.c.spec)).all():
        colors = [stop["color"] for stop in spec["stops"]]
        if spec["name"] != "Coral reef" or colors != [PINK, PURPLE, BLUE, YELLOW]:
            continue
        # Yellow twice in a row stays on yellow.
        spec["stops"] = [
            {"color": color, "temp": None, "brightness": 70, "seconds": 120 if index else 0}
            for index, color in enumerate([BLUE, PURPLE, PINK, YELLOW, YELLOW])
        ]
        connection.execute(table.update().where(table.c.id == key).values(spec=spec))


def downgrade() -> None:
    pass
