"""The audit hash chain (Issue #144): append events and verify them. Tamper evidence only, never proof of correctness.

    payload_hash = SHA-256 of the canonical payload (sorted keys, no layout whitespace)
    record_hash  = SHA-256 of the canonical record {previous_hash, payload_hash, stage, sequence, application_id,
                   decision_id}

so a change to a payload, its stage, its position or what it is about breaks that event, and a change to a record hash
breaks the link of the next event. Detected: changed payloads, deleted middle events, reordered events. Not detected
here: removal of the newest events (needs the external head hash, Issue #145), and a rewrite of the whole chain.

`append_event` never commits: the caller's transaction decides, so an event and the decision it describes are stored
together or not at all. Two writers racing for the same sequence violate the UNIQUE constraints and one rolls back; the
chain does not fork.
"""
import hashlib
import json
import sqlite3
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from backend.app.audit.models import GENESIS_HASH, AuditEvent, NewAuditEvent, Stage
from backend.app.evidence.repository import _rows

Reason = Literal["payload_changed", "event_missing", "order_changed", "link_broken"]


class ChainResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    ok: bool
    checked: int
    first_broken_sequence: int | None = None
    reason: Reason | None = None


def canonical(value: dict[str, Any]) -> str:
    """Stable text for hashing. Raises on values JSON cannot hold (and on NaN) rather than guessing."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def payload_hash(payload: dict[str, Any]) -> str:
    return _sha256(canonical(payload))


def record_hash(
    previous_hash: str, payload_digest: str, stage: str, sequence: int,
    application_id: int | None, decision_id: int | None,
) -> str:
    return _sha256(canonical({
        "previous_hash": previous_hash, "payload_hash": payload_digest, "stage": stage, "sequence": sequence,
        "application_id": application_id, "decision_id": decision_id,
    }))


def _event(row: sqlite3.Row) -> AuditEvent:
    return AuditEvent(
        id=row["id"], sequence=row["sequence"], stage=Stage(row["stage"]), payload=json.loads(row["payload"]),
        application_id=row["application_id"], decision_id=row["decision_id"], payload_hash=row["payload_hash"],
        previous_hash=row["previous_hash"], record_hash=row["record_hash"], created_at=row["created_at"],
    )


def head(db: sqlite3.Connection) -> tuple[int, str]:
    """The newest sequence number and record hash; (0, genesis) for an empty chain."""
    rows = _rows(db, "SELECT sequence, record_hash FROM audit_event ORDER BY sequence DESC LIMIT 1")
    return (rows[0]["sequence"], rows[0]["record_hash"]) if rows else (0, GENESIS_HASH)


def append_event(db: sqlite3.Connection, event: NewAuditEvent) -> AuditEvent:
    """Add the next event to the chain inside the caller's transaction.

    The write lock is taken before the head is read. Otherwise two connections can read the same head and the second
    insert fails on the unique constraint (a 500 for the client). A transaction the caller already opened with a write
    holds that lock; a transaction that has only read is not opened by Python's sqlite3, so none is open here then.
    """
    if not db.in_transaction:
        db.execute("BEGIN IMMEDIATE")
    last_sequence, previous = head(db)
    sequence = last_sequence + 1
    digest = payload_hash(event.payload)
    record = record_hash(previous, digest, event.stage.value, sequence, event.application_id, event.decision_id)
    cur = db.execute(
        "INSERT INTO audit_event(sequence, application_id, decision_id, stage, payload, payload_hash, previous_hash, "
        "record_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (sequence, event.application_id, event.decision_id, event.stage.value, canonical(event.payload), digest,
         previous, record),
    )
    return _event(_rows(db, "SELECT * FROM audit_event WHERE id = ?", (cur.lastrowid,))[0])


def list_events(
    db: sqlite3.Connection, decision_id: int | None = None, application_id: int | None = None
) -> list[AuditEvent]:
    """Events in chain order, optionally only those of one decision or application."""
    where, params = [], []
    if decision_id is not None:
        where.append("decision_id = ?")
        params.append(decision_id)
    if application_id is not None:
        where.append("application_id = ?")
        params.append(application_id)
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    return [_event(r) for r in _rows(db, f"SELECT * FROM audit_event{clause} ORDER BY sequence", tuple(params))]


def verify_chain(db: sqlite3.Connection) -> ChainResult:
    """Check every event in sequence order. Reports the first break and its reason."""
    rows = _rows(db, "SELECT * FROM audit_event ORDER BY sequence")
    expected, previous, last_id = 1, GENESIS_HASH, 0
    for row in rows:
        sequence = row["sequence"]
        if sequence != expected:
            return ChainResult(ok=False, checked=expected - 1, first_broken_sequence=expected, reason="event_missing")
        if row["id"] < last_id:
            return ChainResult(ok=False, checked=expected - 1, first_broken_sequence=sequence, reason="order_changed")
        try:
            digest = payload_hash(json.loads(row["payload"]))
        except (ValueError, TypeError):
            digest = ""
        recomputed = record_hash(
            row["previous_hash"], row["payload_hash"], row["stage"], sequence, row["application_id"],
            row["decision_id"],
        )
        if digest != row["payload_hash"] or recomputed != row["record_hash"]:
            return ChainResult(ok=False, checked=expected - 1, first_broken_sequence=sequence, reason="payload_changed")
        if row["previous_hash"] != previous:
            return ChainResult(ok=False, checked=expected - 1, first_broken_sequence=sequence, reason="link_broken")
        previous, last_id, expected = row["record_hash"], row["id"], expected + 1
    return ChainResult(ok=True, checked=len(rows))


def verify_events(events: Sequence[AuditEvent]) -> ChainResult:
    """Offline check of events taken from an export, which may skip events of other decisions.

    Each event must hash correctly on its own, sequence numbers must increase, and consecutive sequence numbers must
    link. It cannot see removed events between gaps, or removal at the ends: compare the export head with the anchor.
    """
    previous: AuditEvent | None = None
    for checked, event in enumerate(events):
        if previous is not None and event.sequence <= previous.sequence:
            return ChainResult(ok=False, checked=checked, first_broken_sequence=event.sequence, reason="order_changed")
        again = record_hash(
            event.previous_hash, event.payload_hash, event.stage.value, event.sequence, event.application_id,
            event.decision_id,
        )
        try:
            digest = payload_hash(event.payload)
        except (ValueError, TypeError):
            digest = ""
        if digest != event.payload_hash or again != event.record_hash:
            return ChainResult(
                ok=False, checked=checked, first_broken_sequence=event.sequence, reason="payload_changed"
            )
        adjacent = previous is not None and event.sequence == previous.sequence + 1
        if previous is not None and adjacent and event.previous_hash != previous.record_hash:
            return ChainResult(ok=False, checked=checked, first_broken_sequence=event.sequence, reason="link_broken")
        previous = event
    return ChainResult(ok=True, checked=len(events))
