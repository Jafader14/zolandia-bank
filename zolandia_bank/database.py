"""PostgreSQL connection helpers for SQL-based application services."""

from contextlib import contextmanager
from functools import lru_cache
import os
from collections.abc import Iterator, Mapping
from typing import Any

from sqlalchemy import Connection, create_engine, text


def database_url() -> str:
    """Return the configured PostgreSQL URL without requiring a DB at import time."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. See .env.example.")
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgres://")
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


@lru_cache(maxsize=1)
def _engine():
    return create_engine(database_url(), pool_pre_ping=True, future=True)


@contextmanager
def transaction() -> Iterator[Connection]:
    """Yield a SQLAlchemy connection inside one atomic PostgreSQL transaction."""
    with _engine().begin() as connection:
        yield connection


def execute_sql(connection: Connection, statement: str, parameters: Mapping[str, Any] | None = None):
    """Execute a parameterized SQL statement on an existing transaction connection."""
    return connection.execute(text(statement), dict(parameters or {}))
