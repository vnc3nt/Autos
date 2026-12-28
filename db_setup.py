from sqlalchemy import text

from constants import SCHEMA
from models import db


def ensure_schema():
    """Legt Schema und Tabellen an, falls sie fehlen. Andere Schemas bleiben unberührt."""
    with db.engine.begin() as connection:
        # Mehrere Gunicorn-Worker starten gleichzeitig; nur einer darf anlegen.
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtext(:name))"), {"name": SCHEMA})
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        db.metadata.create_all(connection)
        # Spätere Änderungen an Tabellen kommen hierher, z. B.:
        # connection.execute(text(f"ALTER TABLE {SCHEMA}.cars ADD COLUMN IF NOT EXISTS ..."))
