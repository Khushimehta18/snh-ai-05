"""Apply ordered SQL migrations once and record them in schema_version."""
import sqlite3
from pathlib import Path

from backend.app.db.connection import MIGRATIONS_DIR, DatabaseError


def apply_migrations(db: sqlite3.Connection, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Return the names of migrations applied by this call, in order."""
    db.execute(
        "CREATE TABLE IF NOT EXISTS schema_version "
        "(name TEXT PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    done = {row[0] for row in db.execute("SELECT name FROM schema_version")}
    files = sorted(directory.glob("[0-9][0-9][0-9][0-9]_*.sql"))
    names = [f.name for f in files]
    if len(set(f.name[:4] for f in files)) != len(files):
        raise DatabaseError("duplicate migration number")
    unknown = done - set(names)
    if unknown:
        raise DatabaseError(f"database has migrations missing from disk: {sorted(unknown)}")
    applied = []
    for f in files:
        if f.name in done:
            continue
        try:
            # executescript commits first; each migration is its own unit
            db.executescript(f"BEGIN;\n{f.read_text()}\nINSERT INTO schema_version(name) VALUES ('{f.name}');\nCOMMIT;")
        except sqlite3.Error as exc:
            db.rollback()
            raise DatabaseError(f"migration {f.name} failed: {exc}") from exc
        applied.append(f.name)
    return applied
