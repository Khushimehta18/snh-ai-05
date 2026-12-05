import sqlite3
import unittest

from pydantic import ValidationError

from backend.app.db.connection import MIGRATIONS_DIR, connect
from backend.app.db.migrate import apply_migrations
from backend.app.feedback.models import Cause, NewAttribution, NewOutcome, Observed, OutcomeRecord, ReportedBy


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (60000, 20000)")
    db.execute(
        "INSERT INTO decision(application_id, label, reason_code, reason, rules_version, as_of, snapshot) "
        "VALUES (1, 'APPROVE', 'all_rules_passed', 'ok', 'rules-v2', '2026-12-05', '{}')"
    )
    return db


def outcome(db: sqlite3.Connection, **over: object) -> int:
    row: dict[str, object] = {
        "decision_id": 1, "observed": "repaid", "reported_by": "human", "simulated": 1, "reported_at": "2026-12-06",
    }
    row.update(over)
    cur = db.execute(
        f"INSERT INTO outcome({', '.join(row)}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values())
    )
    return int(cur.lastrowid or 0)


def attribution(db: sqlite3.Connection, outcome_id: int, **over: object) -> None:
    row: dict[str, object] = {
        "decision_id": 1, "outcome_id": outcome_id, "primary_cause": "policy_rule_error", "method_version": "v1",
        "evidence": "{}",
    }
    row.update(over)
    db.execute(
        f"INSERT INTO error_attribution({', '.join(row)}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values())
    )


class SchemaTests(unittest.TestCase):
    def test_migration_applies_once(self) -> None:
        db = connect(":memory:")
        expected = sorted(p.name for p in MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        self.assertIn("0007_outcome_attribution.sql", expected)
        self.assertEqual(apply_migrations(db), expected)
        self.assertEqual(apply_migrations(db), [])

    def test_every_result_and_source_is_accepted_and_others_are_not(self) -> None:
        db = fresh()
        for observed in Observed:
            outcome(db, observed=observed.value)
        for by in ("human", "code"):
            outcome(db, reported_by=by)
        with self.assertRaises(sqlite3.IntegrityError):
            outcome(db, observed="paid_late")
        with self.assertRaises(sqlite3.IntegrityError):
            outcome(db, reported_by="bank")

    def test_simulated_source_needs_the_simulated_flag(self) -> None:
        db = fresh()
        outcome(db, reported_by="simulated", simulated=1)
        with self.assertRaises(sqlite3.IntegrityError):
            outcome(db, reported_by="simulated", simulated=0)

    def test_an_outcome_needs_a_real_decision_and_a_short_note(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            outcome(db, decision_id=99)
        with self.assertRaises(sqlite3.IntegrityError):
            outcome(db, source_note="x" * 201)

    def test_outcomes_and_attributions_are_append_only_and_a_correction_is_a_new_row(self) -> None:
        db = fresh()
        first = outcome(db, observed="defaulted")
        second = outcome(db, observed="repaid")  # a correction for the same decision
        self.assertEqual(db.execute("SELECT COUNT(*) FROM outcome WHERE decision_id = 1").fetchone()[0], 2)
        attribution(db, first)
        for sql in (
            "UPDATE outcome SET observed = 'repaid'", "DELETE FROM outcome",
            "UPDATE error_attribution SET method_version = 'x'", "DELETE FROM error_attribution",
        ):
            with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                db.execute(sql)
        self.assertGreater(second, first)

    def test_attribution_causes_are_the_seven_categories(self) -> None:
        db = fresh()
        o = outcome(db)
        self.assertEqual(len(Cause), 7)
        for cause in Cause:
            outcome_id = outcome(db)
            attribution(db, outcome_id, primary_cause=cause.value)
        with self.assertRaises(sqlite3.IntegrityError):
            attribution(db, o, primary_cause="bad_luck")

    def test_secondary_cause_must_differ_and_one_attribution_per_outcome(self) -> None:
        db = fresh()
        o = outcome(db)
        with self.assertRaises(sqlite3.IntegrityError):
            attribution(db, o, primary_cause="evidence_missing", secondary_cause="evidence_missing")
        attribution(db, o, secondary_cause="calibration_error")
        with self.assertRaises(sqlite3.IntegrityError):
            attribution(db, o)


class ModelTests(unittest.TestCase):
    def test_valid_records(self) -> None:
        new = NewOutcome(
            decision_id=1, observed=Observed.REPAID, reported_by=ReportedBy.HUMAN, reported_at="2026-12-06",
            simulated=True,
        )
        self.assertEqual(new.source_note, "")
        rec = OutcomeRecord(**new.model_dump(), id=1, created_at="2026-12-06T00:00:00Z")
        self.assertIs(rec.observed, Observed.REPAID)
        self.assertIs(rec.reported_by, ReportedBy.HUMAN)

    def test_invalid_records_are_rejected(self) -> None:
        base: dict[str, object] = {
            "decision_id": 1, "observed": "repaid", "reported_by": "human", "reported_at": "x", "simulated": True,
        }
        for over in ({"observed": "late"}, {"decision_id": 0}, {"reported_by": "simulated", "simulated": False},
                     {"source_note": "x" * 201}, {"extra": 1}):
            with self.assertRaises(ValidationError, msg=str(over)):
                NewOutcome(**{**base, **over})
        with self.assertRaises(ValidationError):
            NewAttribution(decision_id=1, outcome_id=1, primary_cause="evidence_missing",
                           secondary_cause="evidence_missing", method_version="v1", evidence={})


if __name__ == "__main__":
    unittest.main()
