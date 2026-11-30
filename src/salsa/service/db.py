"""Postgres connections for the service layer.

Connections are configured by the standard libpq environment variables: `PGHOST`, `PGDATABASE`
and `PGUSER` are required; `PGPASSWORD`, `PGPORT` and `PGSSLMODE` are read when set.
"""

import os

import psycopg

REQUIRED_SETTINGS = ("PGHOST", "PGDATABASE", "PGUSER")
CONNECT_TIMEOUT_SECONDS = 5


def connect() -> psycopg.Connection:
    """Open a connection to the serving database."""
    missing = [name for name in REQUIRED_SETTINGS if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Database settings missing from the environment: {', '.join(missing)}")
    return psycopg.connect(connect_timeout=CONNECT_TIMEOUT_SECONDS)
