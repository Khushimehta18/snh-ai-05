"""SQLite connection helper and a reusable append-only guard."""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

BUSY_TIMEOUT_SECONDS = 30.0  # wait this long for another writer instead of failing at once


class DatabaseError(Exception):
    """Raised for database setup problems with a clear message."""


def connect(path: str) -> sqlite3.Connection:
    """Open a database. ':memory:' is allowed for tests."""
    try:
        db = sqlite3.connect(path, timeout=BUSY_TIMEOUT_SECONDS)
    except sqlite3.Error as exc:
        raise DatabaseError(f"cannot open database {path!r}: {exc}") from exc
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def session(path: str) -> Iterator[sqlite3.Connection]:
    """Open a connection for one unit of work and always close it (a connection must stay in its thread)."""
    db = connect(path)
    try:
        yield db
    finally:
        db.close()


def make_append_only(db: sqlite3.Connection, table: str) -> None:
    """Block UPDATE and DELETE on a table with triggers (spike 2).

    Limit: someone with file access can drop the triggers; tamper evidence comes from
    the hash chain added in Phase 7, not from these triggers.
    """
    if not table.isidentifier():
        raise DatabaseError(f"invalid table name {table!r}")
    for op in ("UPDATE", "DELETE"):
        db.execute(
            f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op.lower()} BEFORE {op} ON {table} "
            f"BEGIN SELECT RAISE(ABORT, 'append-only table'); END"
        )


MIGRATIONS_DIR = Path(__file__).parent / "migrations"
