import sqlite3
import unittest
from datetime import date

from pydantic import ValidationError

from backend.app.db.connection import MIGRATIONS_DIR, connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.models import Label, NewDecision, Outcome, RuleResult


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (60000, 20000)")
    return db


def add_decision(db: sqlite3.Connection, label: str = "APPROVE", app_id: int = 1) -> int:
    cur = db.execute(
        "INSERT INTO decision(application_id, label, reason_code, reason, rules_version, as_of, snapshot) "
        "VALUES (?, ?, 'all_rules_passed', 'ok', 'rules-v1', '2026-12-05', '{}')",
        (app_id, label),
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def add_rule(db: sqlite3.Connection, decision_id: int, rule_id: str = "loan_to_income", outcome: str = "pass") -> None:
    db.execute(
        "INSERT INTO rule_result(decision_id, rule_id, rule_version, outcome, inputs, explanation) "
        "VALUES (?, ?, 'rules-v1', ?, '{}', 'x')",
        (decision_id, rule_id, outcome),
    )


class SchemaTests(unittest.TestCase):
    def test_migration_creates_tables_and_applies_once(self) -> None:
        db = connect(":memory:")
        expected = sorted(p.name for p in MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        self.assertIn("0003_decision.sql", expected)
        self.assertEqual(apply_migrations(db), expected)
        self.assertEqual(apply_migrations(db), [])
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertTrue({"decision", "rule_result"} <= names)

    def test_label_and_outcome_must_be_known(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            add_decision(db, "NEEDS_REVIEW")
        d = add_decision(db, "REFER")
        with self.assertRaises(sqlite3.IntegrityError):
            add_rule(db, d, outcome="maybe")

    def test_decision_needs_an_existing_application_and_valid_snapshot(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            add_decision(db, app_id=99)
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO decision(application_id, label, reason_code, reason, rules_version, as_of, snapshot) "
                "VALUES (1, 'APPROVE', 'c', 'r', 'v', '2026-12-05', 'not json')"
            )

    def test_rule_result_needs_a_decision_and_one_result_per_rule(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            add_rule(db, 99)
        d = add_decision(db)
        add_rule(db, d)
        with self.assertRaises(sqlite3.IntegrityError):
            add_rule(db, d)
        add_rule(db, d, "min_income")

    def test_a_second_run_is_a_new_row_and_history_is_kept(self) -> None:
        db = fresh()
        first, second = add_decision(db), add_decision(db, "REFER")
        self.assertNotEqual(first, second)
        self.assertEqual(
            [r[0] for r in db.execute("SELECT label FROM decision WHERE application_id = 1 ORDER BY id")],
            ["APPROVE", "REFER"],
        )

    def test_decisions_and_rule_results_are_append_only(self) -> None:
        db = fresh()
        d = add_decision(db)
        add_rule(db, d)
        for table, column in (("decision", "label"), ("rule_result", "outcome")):
            with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                db.execute(f"UPDATE {table} SET {column} = 'x'")
            with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                db.execute(f"DELETE FROM {table}")


class ModelTests(unittest.TestCase):
    def rule(self, outcome: Outcome = Outcome.PASS) -> RuleResult:
        return RuleResult(
            rule_id="loan_to_income", rule_version="rules-v1", outcome=outcome, inputs={"ratio": 0.33}, explanation="x"
        )

    def decision(self, **kw: object) -> NewDecision:
        base: dict[str, object] = {
            "application_id": 1,
            "label": Label.APPROVE,
            "reason_code": "all_rules_passed",
            "reason": "ok",
            "rules_version": "rules-v1",
            "as_of": date(2026, 12, 5),
            "snapshot": {"evidence": []},
            "rule_results": (self.rule(),),
        }
        return NewDecision.model_validate({**base, **kw})

    def test_valid_decision(self) -> None:
        self.assertEqual(self.decision().label, "APPROVE")

    def test_invalid_decisions_are_rejected(self) -> None:
        cases = ({"label": "NEEDS_REVIEW"}, {"rule_results": ()}, {"rules_version": ""}, {"reason": ""}, {"extra": 1})
        for bad in cases:
            with self.assertRaises(ValidationError, msg=str(bad)):
                self.decision(**bad)

    def test_outcome_values(self) -> None:
        with self.assertRaises(ValidationError):
            RuleResult(rule_id="r", rule_version="v", outcome="maybe", inputs={}, explanation="")


if __name__ == "__main__":
    unittest.main()
