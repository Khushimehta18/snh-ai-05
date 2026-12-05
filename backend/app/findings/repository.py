"""Store and read findings. Idempotent: the same finding (same detector version and as-of date) is stored once."""
import json
import sqlite3
from datetime import date
from typing import Any

from backend.app.evidence.repository import _rows, _run
from backend.app.findings.models import FindingKind, FindingRecord, NewFinding

EDGE_FOR = {
    FindingKind.INCOME_MISMATCH: "contradicts",
    FindingKind.EMPLOYER_MISMATCH: "contradicts",
    FindingKind.DUPLICATE: "duplicates",
}


def insert_findings(db: sqlite3.Connection, findings: list[NewFinding]) -> None:
    """Insert without opening a transaction, so a caller can store findings with a decision atomically."""
    for f in findings:
        db.execute(
            "INSERT OR IGNORE INTO finding(application_id, kind, severity, evidence_ids, evidence_key, details, "
            "detector_version, as_of) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                f.application_id, f.kind.value, f.severity.value, json.dumps(sorted(set(f.evidence_ids))),
                f.evidence_key, json.dumps(f.details, sort_keys=True), f.detector_version, f.as_of.isoformat(),
            ),
        )
        relation = EDGE_FOR.get(f.kind)
        ids = sorted(set(f.evidence_ids))
        if relation and len(ids) == 2:  # an edge joins two evidence items; a finding about one document has none
            db.execute(
                "INSERT OR IGNORE INTO edge(application_id, from_evidence_id, to_evidence_id, relation, created_by) "
                "VALUES (?, ?, ?, ?, ?)",
                (f.application_id, ids[0], ids[1], relation, f"system:{f.detector_version}"),
            )


def add_findings(db: sqlite3.Connection, findings: list[NewFinding]) -> None:
    """Store findings and the edges they imply in one transaction; already stored ones are skipped."""
    _run(db, lambda: insert_findings(db, findings))


def list_findings(db: sqlite3.Connection, application_id: int, as_of: date | None = None) -> list[FindingRecord]:
    sql = "SELECT * FROM finding WHERE application_id = ?"
    params: list[Any] = [application_id]
    if as_of is not None:
        sql, params = sql + " AND as_of = ?", [*params, as_of.isoformat()]
    return [
        FindingRecord(
            id=r["id"], application_id=r["application_id"], kind=r["kind"], severity=r["severity"],
            evidence_ids=tuple(json.loads(r["evidence_ids"])), details=json.loads(r["details"]),
            detector_version=r["detector_version"], as_of=date.fromisoformat(r["as_of"]), created_at=r["created_at"],
        )
        for r in _rows(db, sql + " ORDER BY id", tuple(params))
    ]
