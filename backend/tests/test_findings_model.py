import sqlite3
import unittest
from datetime import date

from pydantic import ValidationError

from backend.app.confidence.models import CalibrationState, ConfidenceComponents, NewConfidence
from backend.app.db.connection import MIGRATIONS_DIR, connect
from backend.app.db.migrate import apply_migrations
from backend.app.findings.models import FindingKind, NewFinding, Severity


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (60000, 20000)")
    return db


def add_finding(db: sqlite3.Connection, kind: str = "income_mismatch", key: str = "1,2", app_id: int = 1) -> None:
    ids = "[" + key + "]"
    db.execute(
        "INSERT INTO finding(application_id, kind, severity, evidence_ids, evidence_key, details, detector_version, "
        "as_of) VALUES (?, ?, 'high', ?, ?, '{}', 'detect-v1', '2026-12-05')",
        (app_id, kind, ids, key),
    )


def add_decision(db: sqlite3.Connection) -> int:
    cur = db.execute(
        "INSERT INTO decision(application_id, label, reason_code, reason, rules_version, as_of, snapshot) "
        "VALUES (1, 'APPROVE', 'all_rules_passed', 'ok', 'rules-v1', '2026-12-05', '{}')"
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def add_confidence(db: sqlite3.Connection, decision_id: int, over: dict[str, object] | None = None) -> None:
    row: dict[str, object] = {
        "decision_id": decision_id, "evidence_confidence": 0.8, "decision_confidence": 0.7, "components": "{}",
        "bucket": "APPROVE:high", "formula_version": "evidence-conf-v1", "calibrator_version": "beta-v1",
        "prior_alpha": 3.2, "prior_beta": 0.8, "bucket_correct": 0, "bucket_total": 0,
    }
    row.update(over or {})
    cols = ", ".join(row)
    db.execute(f"INSERT INTO confidence_record({cols}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values()))


def add_state(db: sqlite3.Connection, correct: int, total: int) -> None:
    db.execute(
        "INSERT INTO calibration_state(bucket, correct, total, calibrator_version) VALUES ('b', ?, ?, 'v')",
        (correct, total),
    )


class SchemaTests(unittest.TestCase):
    def test_migration_creates_the_tables_and_applies_once(self) -> None:
        db = connect(":memory:")
        expected = sorted(p.name for p in MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        self.assertIn("0005_findings_confidence.sql", expected)
        self.assertEqual(apply_migrations(db), expected)
        self.assertEqual(apply_migrations(db), [])
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({"finding", "confidence_record", "calibration_state"} <= names)

    def test_finding_constraints(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            add_finding(db, kind="vibes")
        with self.assertRaises(sqlite3.IntegrityError):
            add_finding(db, app_id=99)
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO finding(application_id, kind, severity, evidence_ids, evidence_key, details, "
                "detector_version, as_of) VALUES (1, 'stale', 'medium', '[1]', '1', '{}', 'v', '2026-12-05')"
            )
        with self.assertRaises(sqlite3.IntegrityError):  # an empty evidence list is not a finding about anything
            db.execute(
                "INSERT INTO finding(application_id, kind, severity, evidence_ids, evidence_key, details, "
                "detector_version, as_of) VALUES (1, 'stale', 'low', '[]', 'x', '{}', 'v', '2026-12-05')"
            )

    def test_the_same_finding_cannot_be_stored_twice_but_another_date_or_version_can(self) -> None:
        db = fresh()
        add_finding(db)
        with self.assertRaises(sqlite3.IntegrityError):
            add_finding(db)
        add_finding(db, key="1,3")
        db.execute(
            "INSERT INTO finding(application_id, kind, severity, evidence_ids, evidence_key, details, "
            "detector_version, as_of) VALUES (1, 'income_mismatch', 'high', '[1,2]', '1,2', '{}', 'detect-v1', "
            "'2026-12-06')"
        )
        self.assertEqual(db.execute("SELECT COUNT(*) FROM finding").fetchone()[0], 3)

    def test_confidence_record_constraints(self) -> None:
        db = fresh()
        d = add_decision(db)
        bad_rows: tuple[dict[str, object], ...] = (
            {"evidence_confidence": 1.2}, {"decision_confidence": -0.1}, {"prior_alpha": 0}, {"prior_beta": -1},
            {"bucket_correct": 3, "bucket_total": 2}, {"bucket": ""}, {"components": "not json"}, {"decision_id": 99},
        )
        for bad in bad_rows:
            with self.assertRaises(sqlite3.IntegrityError, msg=str(bad)):
                add_confidence(db, d, bad)
        add_confidence(db, d)
        with self.assertRaises(sqlite3.IntegrityError):  # one confidence record per decision
            add_confidence(db, d)

    def test_calibration_state_constraints(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            add_state(db, 3, 2)
        add_state(db, 2, 3)
        add_state(db, 3, 4)
        latest = db.execute("SELECT correct, total FROM calibration_state WHERE bucket='b' ORDER BY id DESC").fetchone()
        self.assertEqual(tuple(latest), (3, 4))

    def test_all_three_tables_are_append_only(self) -> None:
        db = fresh()
        add_finding(db)
        add_confidence(db, add_decision(db))
        add_state(db, 1, 1)
        tables = (("finding", "severity"), ("confidence_record", "bucket"), ("calibration_state", "bucket"))
        for table, column in tables:
            with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                db.execute(f"UPDATE {table} SET {column} = 'x'")
            with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                db.execute(f"DELETE FROM {table}")


class ModelTests(unittest.TestCase):
    def finding(self, **over: object) -> NewFinding:
        base: dict[str, object] = {
            "application_id": 1, "kind": FindingKind.INCOME_MISMATCH, "severity": Severity.HIGH,
            "evidence_ids": (2, 1), "details": {"ratio": 0.37}, "detector_version": "detect-v1",
            "as_of": date(2026, 12, 5),
        }
        return NewFinding.model_validate({**base, **over})

    def test_evidence_key_ignores_order_and_repeats(self) -> None:
        self.assertEqual(self.finding().evidence_key, "1,2")
        self.assertEqual(self.finding(evidence_ids=(1, 2, 2, 1)).evidence_key, "1,2")

    def test_invalid_findings_are_rejected(self) -> None:
        cases = ({"kind": "vibes"}, {"severity": "medium"}, {"evidence_ids": ()}, {"detector_version": ""}, {"x": 1})
        for bad in cases:
            with self.assertRaises(ValidationError, msg=str(bad)):
                self.finding(**bad)

    def components(self, **over: float) -> ConfidenceComponents:
        base = {"reliability": 0.9, "coverage": 1.0, "freshness": 0.8, "consistency": 1.0}
        return ConfidenceComponents(**{**base, **over})

    def test_components_are_separate_and_bounded(self) -> None:
        fields = {"reliability", "coverage", "freshness", "consistency"}
        self.assertEqual(set(ConfidenceComponents.model_fields), fields)
        for name in ("reliability", "coverage", "freshness", "consistency"):
            for value in (-0.01, 1.01):
                with self.assertRaises(ValidationError):
                    self.components(**{name: value})

    def confidence(self, **over: object) -> NewConfidence:
        base: dict[str, object] = {
            "decision_id": 1, "evidence_confidence": 0.8, "decision_confidence": 0.8, "components": self.components(),
            "bucket": "APPROVE:high", "formula_version": "evidence-conf-v1", "calibrator_version": "beta-v1",
            "prior_alpha": 3.2, "prior_beta": 0.8, "bucket_correct": 0, "bucket_total": 0,
        }
        return NewConfidence.model_validate({**base, **over})

    def test_confidence_is_uncalibrated_until_an_outcome_arrives(self) -> None:
        self.assertFalse(self.confidence().calibrated)
        self.assertTrue(self.confidence(bucket_correct=2, bucket_total=3).calibrated)

    def test_invalid_confidence_is_rejected(self) -> None:
        cases = (
            {"decision_confidence": 1.5}, {"prior_alpha": 0}, {"bucket_correct": 3, "bucket_total": 2}, {"bucket": ""},
        )
        for bad in cases:
            with self.assertRaises(ValidationError, msg=str(bad)):
                self.confidence(**bad)
        with self.assertRaises(ValidationError):
            CalibrationState(bucket="b", correct=3, total=2, calibrator_version="v")


if __name__ == "__main__":
    unittest.main()
