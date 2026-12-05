"""Counts over the newest outcome of each decision (Issue #170). Pending decisions are counted apart and are never in
the right or wrong counts (FR15). Everything here is simulated in this project."""
import sqlite3
from collections import Counter

from pydantic import BaseModel

from backend.app.evidence.repository import _rows
from backend.app.feedback.config import OutcomeRules
from backend.app.feedback.outcomes import correctness


class LabelCount(BaseModel):
    right: int = 0
    wrong: int = 0


class Summary(BaseModel):
    decisions: int
    with_outcome: int
    pending: int
    by_label: dict[str, LabelCount]
    by_primary_cause: dict[str, int]
    by_secondary_cause: dict[str, int]


def summarize(db: sqlite3.Connection, rules: OutcomeRules) -> Summary:
    total = int(db.execute("SELECT COUNT(*) FROM decision").fetchone()[0])
    rows = _rows(
        db,
        "SELECT d.label AS label, o.observed AS observed, a.primary_cause AS primary_cause, "
        "a.secondary_cause AS secondary_cause FROM outcome o JOIN decision d ON d.id = o.decision_id "
        "LEFT JOIN error_attribution a ON a.outcome_id = o.id "
        "WHERE o.id = (SELECT MAX(id) FROM outcome WHERE decision_id = o.decision_id)",
    )
    by_label: dict[str, LabelCount] = {}
    primary: Counter[str] = Counter()
    secondary: Counter[str] = Counter()
    for r in rows:
        counts = by_label.setdefault(r["label"], LabelCount())
        if correctness(r["label"], r["observed"], rules):
            counts.right += 1
        else:
            counts.wrong += 1
        if r["primary_cause"]:
            primary[r["primary_cause"]] += 1
        if r["secondary_cause"]:
            secondary[r["secondary_cause"]] += 1
    return Summary(
        decisions=total, with_outcome=len(rows), pending=total - len(rows), by_label=by_label,
        by_primary_cause=dict(primary), by_secondary_cause=dict(secondary),
    )
