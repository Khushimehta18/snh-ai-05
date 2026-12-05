import sqlite3
import unittest

from pydantic import ValidationError

from backend.app.db.connection import connect, make_append_only
from backend.app.db.migrate import apply_migrations
from backend.app.evidence.models import NewEdge, NewEvidence, NewSource, Relation, Status, StatusEvent

H = "a" * 64


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (60000, 20000)")
    db.execute(
        "INSERT INTO source(name, source_type, reliability, reliability_basis) VALUES ('s', 'payslip', 0.7, 'proposal')"
    )
    return db


def add_evidence(db: sqlite3.Connection, h: str = H, app_id: int = 1) -> int:
    cur = db.execute(
        "INSERT INTO evidence(application_id, source_id, doc_type, content, content_hash, source_timestamp) "
        "VALUES (?, 1, 'payslip', '{}', ?, '2026-11-20')",
        (app_id, h),
    )
    assert cur.lastrowid is not None
    return cur.lastrowid


def add_edge(db: sqlite3.Connection, a: int, b: int, relation: str = "supports", app_id: int = 1) -> None:
    db.execute(
        "INSERT INTO edge(application_id, from_evidence_id, to_evidence_id, relation, created_by) "
        "VALUES (?, ?, ?, ?, 't')",
        (app_id, a, b, relation),
    )


def add_status(db: sqlite3.Connection, e: int, status: str = "raw", reason: str = "r") -> None:
    db.execute(
        "INSERT INTO evidence_status_event(evidence_id, status, reason, actor) VALUES (?, ?, ?, 'a')",
        (e, status, reason),
    )


class SchemaTests(unittest.TestCase):
    def test_migration_creates_tables_and_applies_once(self) -> None:
        db = connect(":memory:")
        self.assertEqual(apply_migrations(db), ["0001_smoke.sql", "0002_evidence.sql"])
        self.assertEqual(apply_migrations(db), [])
        names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expected = {"application", "source", "evidence", "evidence_status_event", "interpretation", "edge"}
        self.assertTrue(expected <= names)

    def test_evidence_rejects_bad_hash_and_invalid_json(self) -> None:
        db = fresh()
        with self.assertRaises(sqlite3.IntegrityError):
            add_evidence(db, "short")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute(
                "INSERT INTO evidence(application_id, source_id, doc_type, content, content_hash, source_timestamp) "
                "VALUES (1, 1, 'payslip', 'not json', ?, 'x')",
                (H,),
            )

    def test_same_content_twice_in_one_application_is_rejected(self) -> None:
        db = fresh()
        add_evidence(db)
        with self.assertRaises(sqlite3.IntegrityError):
            add_evidence(db)

    def test_status_must_be_known(self) -> None:
        db = fresh()
        e = add_evidence(db)
        add_status(db, e, "raw")
        with self.assertRaises(sqlite3.IntegrityError):
            add_status(db, e, "approved")

    def test_edge_rules(self) -> None:
        db = fresh()
        a, b = add_evidence(db), add_evidence(db, "b" * 64)
        add_edge(db, a, b)
        with self.assertRaises(sqlite3.IntegrityError):  # self edge
            add_edge(db, a, a)
        with self.assertRaises(sqlite3.IntegrityError):  # unknown relation
            add_edge(db, b, a, "causes")

    def test_edge_across_applications_is_rejected(self) -> None:
        db = fresh()
        db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (1, 1)")
        a, other = add_evidence(db), add_evidence(db, H, app_id=2)
        with self.assertRaisesRegex(sqlite3.DatabaseError, "same|belong"):
            add_edge(db, a, other)

    def test_tables_are_append_only(self) -> None:
        db = fresh()
        e = add_evidence(db)
        add_status(db, e)
        db.execute(
            "INSERT INTO interpretation(evidence_id, fields, provider, model, prompt_version) "
            "VALUES (?, '{}', 'p', 'm', 'v')",
            (e,),
        )
        changes = [
            ("source", "name"),
            ("evidence", "doc_type"),
            ("evidence_status_event", "reason"),
            ("interpretation", "model"),
        ]
        for table, column in changes:
            with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                db.execute(f"UPDATE {table} SET {column}='x'")
            with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                db.execute(f"DELETE FROM {table}")

    def test_migration_triggers_match_the_helper(self) -> None:
        # the helper must give the same refusal as the SQL in the migration
        db = fresh()
        db.execute("CREATE TABLE t(x)")
        make_append_only(db, "t")
        db.execute("INSERT INTO t VALUES (1)")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("UPDATE t SET x=2")


class ModelTests(unittest.TestCase):
    def test_evidence_model_validates_hash(self) -> None:
        def make(h: str) -> NewEvidence:
            return NewEvidence(
                application_id=1, source_id=1, doc_type="payslip", content={"income": 1},
                source_timestamp="2026-11-20", content_hash=h,
            )

        self.assertFalse(make(H).injection_flag)
        with self.assertRaises(ValidationError):
            make("XYZ")

    def test_edge_and_status_models(self) -> None:
        with self.assertRaises(ValidationError):
            NewEdge(application_id=1, from_evidence_id=2, to_evidence_id=2, relation=Relation.SUPPORTS, created_by="t")
        with self.assertRaises(ValidationError):
            NewEdge(application_id=1, from_evidence_id=1, to_evidence_id=2, relation="causes", created_by="t")
        with self.assertRaises(ValidationError):
            StatusEvent(evidence_id=1, status="approved", reason="x", actor="y")
        self.assertEqual(StatusEvent(evidence_id=1, status=Status.RAW, reason="r", actor="a").status, "raw")

    def test_source_reliability_range_and_basis(self) -> None:
        with self.assertRaises(ValidationError):
            NewSource(name="s", source_type="t", reliability=1.5, reliability_basis="b")
        with self.assertRaises(ValidationError):
            NewSource(name="s", source_type="t", reliability=0.5, reliability_basis="")


if __name__ == "__main__":
    unittest.main()
