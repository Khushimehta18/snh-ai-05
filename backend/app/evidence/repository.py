"""Writes and reads the evidence tables. All SQL for evidence lives here (Issue #78).

Each write is one transaction: it commits or leaves nothing behind. Evidence is append-only,
so the current status is the latest row in evidence_status_event.
"""
import hashlib
import json
import re
import sqlite3
from collections.abc import Callable
from typing import Any, NamedTuple, TypeVar

from backend.app.db.connection import DatabaseError
from backend.app.evidence.models import (
    ApplicationRecord,
    EdgeRecord,
    EvidenceRecord,
    IngestDocument,
    InterpretationRecord,
    NewApplication,
    NewEdge,
    NewEvidence,
    NewInterpretation,
    NewSource,
    Status,
    StatusEvent,
)

T = TypeVar("T")

_EVIDENCE_SQL = (
    "SELECT e.id, e.application_id, e.source_id, e.doc_type, e.content, e.free_text, e.content_hash, "
    "e.source_timestamp, e.retrieved_at, e.injection_flag, "
    "(SELECT status FROM evidence_status_event s WHERE s.evidence_id = e.id ORDER BY s.id DESC LIMIT 1) AS status, "
    "src.name AS source_name, src.reliability, src.reliability_basis "
    "FROM evidence e JOIN source src ON src.id = e.source_id"
)


def content_hash(content: dict[str, Any], free_text: str = "") -> str:
    """SHA-256 of the canonical form: sorted keys, no layout whitespace, free text with whitespace collapsed.

    Source and timestamps are not part of the hash, so the same document from two sources is one document.
    """
    canonical = json.dumps(
        {"content": content, "free_text": re.sub(r"\s+", " ", free_text).strip()},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def _run(db: sqlite3.Connection, work: Callable[[], T]) -> T:
    """Run work in a transaction; roll back and raise DatabaseError on a constraint or SQL failure."""
    try:
        with db:
            return work()
    except sqlite3.Error as exc:
        raise DatabaseError(str(exc)) from exc


def _insert(db: sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> int:
    row_id = db.execute(sql, params).lastrowid
    if row_id is None:
        raise DatabaseError("insert returned no row id")
    return row_id


def _add_application(db: sqlite3.Connection, app: NewApplication) -> int:
    return _insert(
        db,
        "INSERT INTO application(external_ref, stated_income, requested_amount) VALUES (?, ?, ?)",
        (app.external_ref, app.stated_income, app.requested_amount),
    )


def add_application(db: sqlite3.Connection, app: NewApplication) -> int:
    return _run(db, lambda: _add_application(db, app))


def get_application(db: sqlite3.Connection, application_id: int) -> ApplicationRecord | None:
    rows = _rows(db, "SELECT * FROM application WHERE id = ?", (application_id,))
    return ApplicationRecord(**dict(rows[0])) if rows else None


def _add_source(db: sqlite3.Connection, src: NewSource) -> int:
    return _insert(
        db,
        "INSERT INTO source(name, source_type, reliability, reliability_basis) VALUES (?, ?, ?, ?)",
        (src.name, src.source_type, src.reliability, src.reliability_basis),
    )


def add_source(db: sqlite3.Connection, src: NewSource) -> int:
    return _run(db, lambda: _add_source(db, src))


def _get_or_create_source(db: sqlite3.Connection, src: NewSource) -> int:
    """Sources are append-only, so an identical source is reused and a changed one becomes a new row."""
    row = db.execute(
        "SELECT id FROM source WHERE name = ? AND source_type = ? AND reliability = ? AND reliability_basis = ?",
        (src.name, src.source_type, src.reliability, src.reliability_basis),
    ).fetchone()
    return int(row[0]) if row else _add_source(db, src)


def _add_evidence(db: sqlite3.Connection, ev: NewEvidence) -> tuple[int, bool]:
    row = db.execute(
        "SELECT id FROM evidence WHERE application_id = ? AND content_hash = ?",
        (ev.application_id, ev.content_hash),
    ).fetchone()
    if row:
        return int(row[0]), False
    evidence_id = _insert(
        db,
        "INSERT INTO evidence(application_id, source_id, doc_type, content, free_text, content_hash, "
        "source_timestamp, injection_flag) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            ev.application_id,
            ev.source_id,
            ev.doc_type,
            json.dumps(ev.content, sort_keys=True),
            ev.free_text,
            ev.content_hash,
            ev.source_timestamp,
            int(ev.injection_flag),
        ),
    )
    db.execute(
        "INSERT INTO evidence_status_event(evidence_id, status, reason, actor) VALUES (?, 'raw', ?, ?)",
        (evidence_id, "ingested", "system:ingest"),
    )
    return evidence_id, True


def _new_evidence(
    application_id: int,
    source_id: int,
    doc_type: str,
    content: dict[str, Any],
    source_timestamp: str,
    free_text: str,
    injection_flag: bool,
) -> NewEvidence:
    return NewEvidence(
        application_id=application_id,
        source_id=source_id,
        doc_type=doc_type,
        content=content,
        free_text=free_text,
        content_hash=content_hash(content, free_text),
        source_timestamp=source_timestamp,
        injection_flag=injection_flag,
    )


def add_evidence(
    db: sqlite3.Connection,
    application_id: int,
    source_id: int,
    doc_type: str,
    content: dict[str, Any],
    source_timestamp: str,
    free_text: str = "",
    injection_flag: bool = False,
) -> tuple[int, bool]:
    """Store raw evidence. Returns (evidence id, created).

    Content already stored for this application is not stored again: the existing id comes back with
    created False. A new item gets a status event 'raw' in the same transaction.
    """
    ev = _new_evidence(application_id, source_id, doc_type, content, source_timestamp, free_text, injection_flag)
    return _run(db, lambda: _add_evidence(db, ev))


class Ingested(NamedTuple):
    evidence_id: int
    created: bool
    content_hash: str


def ingest_application(
    db: sqlite3.Connection, app: NewApplication, documents: list[IngestDocument]
) -> tuple[int, list[Ingested]]:
    """Store an application with all its documents in one transaction: all of it or nothing."""

    def work() -> tuple[int, list[Ingested]]:
        application_id = _add_application(db, app)
        out = []
        for doc in documents:
            ev = _new_evidence(
                application_id,
                _get_or_create_source(db, doc.source),
                doc.doc_type,
                doc.content,
                doc.source_timestamp,
                doc.free_text,
                doc.injection_flag,
            )
            evidence_id, created = _add_evidence(db, ev)
            out.append(Ingested(evidence_id, created, ev.content_hash))
        return application_id, out

    return _run(db, work)


def _evidence(row: sqlite3.Row) -> EvidenceRecord:
    d = dict(row)
    d["content"] = json.loads(d["content"])
    d["injection_flag"] = bool(d["injection_flag"])
    return EvidenceRecord(**d)


def _rows(db: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    cur = db.cursor()
    cur.row_factory = sqlite3.Row
    return cur.execute(sql, params).fetchall()


def get_evidence(db: sqlite3.Connection, evidence_id: int) -> EvidenceRecord | None:
    rows = _rows(db, _EVIDENCE_SQL + " WHERE e.id = ?", (evidence_id,))
    return _evidence(rows[0]) if rows else None


def list_evidence(db: sqlite3.Connection, application_id: int) -> list[EvidenceRecord]:
    rows = _rows(db, _EVIDENCE_SQL + " WHERE e.application_id = ? ORDER BY e.id", (application_id,))
    return [_evidence(r) for r in rows]


def record_status(db: sqlite3.Connection, event: StatusEvent) -> int:
    return _run(
        db,
        lambda: _insert(
            db,
            "INSERT INTO evidence_status_event(evidence_id, status, reason, actor) VALUES (?, ?, ?, ?)",
            (event.evidence_id, event.status.value, event.reason, event.actor),
        ),
    )


def status_history(db: sqlite3.Connection, evidence_id: int) -> list[tuple[Status, str, str]]:
    """(status, reason, actor) oldest first."""
    rows = db.execute(
        "SELECT status, reason, actor FROM evidence_status_event WHERE evidence_id = ? ORDER BY id", (evidence_id,)
    )
    return [(Status(s), r, a) for s, r, a in rows]


def insert_interpretation(db: sqlite3.Connection, item: NewInterpretation) -> int:
    """Insert without opening a transaction, so a caller can store it with its audit event atomically."""
    return _insert(
        db,
        "INSERT INTO interpretation(evidence_id, fields, provider, model, prompt_version, fell_back) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            item.evidence_id,
            json.dumps(item.fields, sort_keys=True),
            item.provider,
            item.model,
            item.prompt_version,
            int(item.fell_back),
        ),
    )


def add_interpretation(db: sqlite3.Connection, item: NewInterpretation) -> int:
    return _run(db, lambda: insert_interpretation(db, item))


def list_interpretations(db: sqlite3.Connection, evidence_id: int) -> list[InterpretationRecord]:
    out = []
    for r in _rows(db, "SELECT * FROM interpretation WHERE evidence_id = ? ORDER BY id", (evidence_id,)):
        d = dict(r)
        d["fields"] = json.loads(d["fields"])
        d["fell_back"] = bool(d["fell_back"])
        out.append(InterpretationRecord(**d))
    return out


def add_edge(db: sqlite3.Connection, edge: NewEdge) -> int:
    return _run(
        db,
        lambda: _insert(
            db,
            "INSERT INTO edge(application_id, from_evidence_id, to_evidence_id, relation, created_by) "
            "VALUES (?, ?, ?, ?, ?)",
            (edge.application_id, edge.from_evidence_id, edge.to_evidence_id, edge.relation.value, edge.created_by),
        ),
    )


def list_edges(db: sqlite3.Connection, application_id: int) -> list[EdgeRecord]:
    rows = _rows(db, "SELECT * FROM edge WHERE application_id = ? ORDER BY id", (application_id,))
    return [EdgeRecord(**dict(r)) for r in rows]
