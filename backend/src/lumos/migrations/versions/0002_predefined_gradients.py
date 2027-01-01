"""predefined gradients

Added as ordinary rows, once, so they can be edited and deleted ones stay deleted.
"""

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

Step = tuple[str | int, int, int]


def _gradient(
    name: str, steps: list[Step], *, loop: str = "none", ending: str = "hold", wave: int = 0
) -> dict[str, Any]:
    """A step is (colour or white temperature, brightness, seconds to get there)."""
    return {
        "name": name,
        "stops": [
            {
                "color": tone if isinstance(tone, str) else None,
                "temp": tone if isinstance(tone, int) else None,
                "brightness": brightness,
                "seconds": seconds,
            }
            for tone, brightness, seconds in steps
        ],
        "loop": loop,
        "ending": ending,
        "wave_seconds": wave,
    }


def _calm(name: str, colors: list[str], brightness: int) -> dict[str, Any]:
    """Two minutes per colour, back and forth, moving across the lamps."""
    steps: list[Step] = [(color, brightness, 120 if i else 0) for i, color in enumerate(colors)]
    return _gradient(name, steps, loop="pingpong", wave=20)


GRADIENTS = [
    # Peach, coral, salmon pink, deep coral red.
    _calm("Coral", ["#ff9a4d", "#ff5a30", "#ff4060", "#ff2a1a"], 70),
    _calm("Northern lights", ["#00ff50", "#00ffb0", "#0060ff", "#8000ff"], 60),
    # Moss, leaf, deep green, amber light.
    _calm("Forest", ["#70a000", "#20d000", "#00a030", "#ffa000"], 60),
    _gradient(
        "Sunrise",
        [
            ("#ff1800", 10, 0),
            ("#ff6000", 30, 8 * 60),
            (2700, 60, 10 * 60),
            (4000, 85, 6 * 60),
            (6500, 100, 6 * 60),
        ],
    ),
    _gradient(
        "Sunset to bedtime",
        [
            (2700, 60, 0),
            ("#ff7a00", 35, 12 * 60),
            ("#ff3000", 20, 10 * 60),
            ("#c01000", 10, 8 * 60),
        ],
        ending="off",
    ),
]


def upgrade() -> None:
    table = sa.table("gradients", sa.column("spec", sa.JSON))
    op.bulk_insert(table, [{"spec": spec} for spec in GRADIENTS])


def downgrade() -> None:
    # They may have been edited since, so they are left in place.
    pass
