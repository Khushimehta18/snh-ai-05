"""External head hash anchor (Issue #145): catches removal of the newest audit events.

Spike 2: deleting the last events leaves a chain that still verifies. After each committed append the head (sequence
and record hash) is also written to a separate file; verification compares file and database. The file is replaced
atomically, so a crash leaves the old or the new value, never half of one.

Limits: someone who can rewrite both the database and this file is not detected, and a file on the same disk is only as
safe as that disk. Keep a copy elsewhere (the JSON export prints the head) when that matters. A missing or unreadable
anchor is reported as unverified, never as ok.
"""
import json
import logging
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.app.audit.chain import head
from backend.app.evidence.repository import _rows

log = logging.getLogger(__name__)
Status = Literal["ok", "anchor_missing", "anchor_unreadable", "tail_truncated", "head_mismatch", "anchor_behind"]


class Anchor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sequence: int = Field(ge=0)
    head_hash: str = Field(min_length=64, max_length=64)


class AnchorResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    ok: bool
    status: Status
    database_sequence: int
    anchor_sequence: int | None = None


def default_anchor_path(database_path: str, configured: str = "") -> Path | None:
    """The configured file, else `<database>.audit-head`; None for an in-memory database (nothing to anchor to)."""
    if configured:
        return Path(configured)
    if database_path in ("", ":memory:") or database_path.startswith("file::memory:"):
        return None
    return Path(f"{database_path}.audit-head")


def write_anchor(path: Path, anchor: Anchor) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(anchor.model_dump_json())
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read_anchor(path: Path) -> Anchor | None:
    """None when the file does not exist; ValueError when it exists but is not a valid anchor."""
    try:
        text = path.read_text()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise ValueError(f"cannot read anchor {str(path)!r}: {exc}") from exc
    try:
        return Anchor.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ValueError(f"invalid anchor {str(path)!r}") from exc


def refresh_anchor(db: sqlite3.Connection, path: Path | None) -> Anchor | None:
    """Write the committed head to the anchor file. Call after the transaction commits, never inside it."""
    if path is None:
        return None
    sequence, head_hash = head(db)
    anchor = Anchor(sequence=sequence, head_hash=head_hash)
    write_anchor(path, anchor)
    return anchor


def verify_with_anchor(db: sqlite3.Connection, path: Path | None) -> AnchorResult:
    sequence, head_hash = head(db)
    if path is None:
        return AnchorResult(ok=False, status="anchor_missing", database_sequence=sequence)
    try:
        anchor = read_anchor(path)
    except ValueError:
        return AnchorResult(ok=False, status="anchor_unreadable", database_sequence=sequence)
    if anchor is None:
        empty = sequence == 0  # nothing has been chained yet, so there is nothing to anchor
        return AnchorResult(ok=empty, status="ok" if empty else "anchor_missing", database_sequence=sequence)
    seen = anchor.sequence
    if sequence < seen:
        return AnchorResult(ok=False, status="tail_truncated", database_sequence=sequence, anchor_sequence=seen)
    if sequence == seen:
        same = head_hash == anchor.head_hash
        return AnchorResult(
            ok=same, status="ok" if same else "head_mismatch", database_sequence=sequence, anchor_sequence=seen
        )
    at_anchor = _rows(db, "SELECT record_hash FROM audit_event WHERE sequence = ?", (seen,))
    consistent = seen == 0 or (bool(at_anchor) and at_anchor[0]["record_hash"] == anchor.head_hash)
    status: Status = "anchor_behind" if consistent else "head_mismatch"
    return AnchorResult(ok=False, status=status, database_sequence=sequence, anchor_sequence=seen)


def refresh_after_commit(db: sqlite3.Connection, path: Path | None) -> bool:
    """Refresh the anchor once a transaction has committed. A failed write is logged, not raised: the events are stored,
    and verification then reports `anchor_behind` until the anchor is written again."""
    try:
        refresh_anchor(db, path)
    except OSError as exc:
        log.error("could not write the audit anchor %s: %s", path, type(exc).__name__)
        return False
    return True
