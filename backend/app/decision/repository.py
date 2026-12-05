"""Store and read decisions. Append-only: every run adds a decision and its rule results in one transaction."""
import json
import sqlite3
from datetime import date

from backend.app.decision.models import DecisionRecord, NewDecision, RuleResult
from backend.app.evidence.repository import _rows, _run


def insert_decision(db: sqlite3.Connection, decision: NewDecision) -> int:
    """Insert without opening a transaction, so a caller can store a decision with its other rows atomically."""
    cur = db.execute(
        "INSERT INTO decision(application_id, label, reason_code, reason, rules_version, as_of, snapshot) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            decision.application_id, decision.label.value, decision.reason_code, decision.reason,
            decision.rules_version, decision.as_of.isoformat(), json.dumps(decision.snapshot, sort_keys=True),
        ),
    )
    decision_id = cur.lastrowid
    assert decision_id is not None
    db.executemany(
        "INSERT INTO rule_result(decision_id, rule_id, rule_version, outcome, inputs, explanation) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                decision_id, r.rule_id, r.rule_version, r.outcome.value,
                json.dumps(r.inputs, sort_keys=True), r.explanation,
            )
            for r in decision.rule_results
        ],
    )
    return decision_id


def add_decision(db: sqlite3.Connection, decision: NewDecision) -> int:
    return _run(db, lambda: insert_decision(db, decision))


def _record(db: sqlite3.Connection, row: sqlite3.Row) -> DecisionRecord:
    results = _rows(db, "SELECT * FROM rule_result WHERE decision_id = ? ORDER BY id", (row["id"],))
    return DecisionRecord(
        id=row["id"], application_id=row["application_id"], label=row["label"], reason_code=row["reason_code"],
        reason=row["reason"], rules_version=row["rules_version"], as_of=date.fromisoformat(row["as_of"]),
        snapshot=json.loads(row["snapshot"]), created_at=row["created_at"],
        rule_results=tuple(
            RuleResult(
                rule_id=r["rule_id"], rule_version=r["rule_version"], outcome=r["outcome"],
                inputs=json.loads(r["inputs"]), explanation=r["explanation"],
            )
            for r in results
        ),
    )


def list_decisions(db: sqlite3.Connection, application_id: int) -> list[DecisionRecord]:
    """All decisions of an application, oldest first."""
    rows = _rows(db, "SELECT * FROM decision WHERE application_id = ? ORDER BY id", (application_id,))
    return [_record(db, r) for r in rows]


def latest_decision(db: sqlite3.Connection, application_id: int) -> DecisionRecord | None:
    rows = _rows(db, "SELECT * FROM decision WHERE application_id = ? ORDER BY id DESC LIMIT 1", (application_id,))
    return _record(db, rows[0]) if rows else None


def get_decision(db: sqlite3.Connection, decision_id: int) -> DecisionRecord | None:
    rows = _rows(db, "SELECT * FROM decision WHERE id = ?", (decision_id,))
    return _record(db, rows[0]) if rows else None
