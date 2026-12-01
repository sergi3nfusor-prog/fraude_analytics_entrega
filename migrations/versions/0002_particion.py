"""Reclasificar transacciones históricas anteriores a 2023."""
from datetime import datetime

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

transacciones = sa.table("transacciones", sa.column("timestamp", sa.DateTime),
                        sa.column("particion", sa.String))


def upgrade():
    op.execute(transacciones.update().where(transacciones.c.timestamp < datetime(2023, 1, 1))
               .values(particion="nueva"))


def downgrade():
    op.execute(transacciones.update().where(transacciones.c.timestamp < datetime(2023, 1, 1))
               .values(particion="entrenamiento"))
