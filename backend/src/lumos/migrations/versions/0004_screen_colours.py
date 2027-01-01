"""stored lamp colours become screen colours

Presets, and what a running gradient restores, held LED levels read from the lamps.
Colours are now gamma corrected on the way to a lamp, so convert them to keep their look.
"""

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _convert(light: dict[str, Any] | None) -> None:
    if light and (color := light.get("color")):
        levels = (int(color[i : i + 2], 16) for i in (1, 3, 5))
        light["color"] = "#" + "".join(f"{round(255 * (v / 255) ** (1 / 2.2)):02x}" for v in levels)


def upgrade() -> None:
    connection = op.get_bind()
    presets = sa.table("presets", sa.column("id", sa.Integer), sa.column("lights", sa.JSON))
    for key, lights in connection.execute(sa.select(presets.c.id, presets.c.lights)).all():
        for light in lights.values():
            _convert(light)
        connection.execute(presets.update().where(presets.c.id == key).values(lights=lights))
    runs = sa.table("runs", sa.column("id", sa.Integer), sa.column("members", sa.JSON))
    for key, members in connection.execute(sa.select(runs.c.id, runs.c.members)).all():
        for member in members:
            _convert(member["previous"])
        connection.execute(runs.update().where(runs.c.id == key).values(members=members))


def downgrade() -> None:
    pass
