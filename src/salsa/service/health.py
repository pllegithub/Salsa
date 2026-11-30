"""Database health check: which database and role the service connects as, and the server time."""

from dataclasses import dataclass
from datetime import datetime

from psycopg.rows import class_row

from salsa.service.db import connect


@dataclass(frozen=True)
class DatabaseHealth:
    database: str
    user: str
    server_time: datetime


def fetch_database_health() -> DatabaseHealth:
    """Return one row from the serving database, proving the connection and role work."""
    with connect() as conn, conn.cursor(row_factory=class_row(DatabaseHealth)) as cur:
        row = cur.execute(
            'select current_database() as database, current_user as "user", now() as server_time'
        ).fetchone()
    if row is None:
        raise RuntimeError("The health query returned no row")
    return row
