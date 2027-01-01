"""predefined looping gradients start at a random place"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

NAMES = {"Coral", "Coral reef", "Northern lights", "Forest"}


def upgrade() -> None:
    connection = op.get_bind()
    table = sa.table("gradients", sa.column("id", sa.Integer), sa.column("spec", sa.JSON))
    for key, spec in connection.execute(sa.select(table.c.id, table.c.spec)).all():
        if spec["name"] in NAMES and spec["loop"] != "none":
            spec["random_start"] = True
            connection.execute(table.update().where(table.c.id == key).values(spec=spec))


def downgrade() -> None:
    pass
