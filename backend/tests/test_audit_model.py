import sqlite3
import unittest
from typing import Any

from pydantic import ValidationError

from backend.app.audit.models import GENESIS_HASH, AuditEvent, NewAuditEvent, Stage
from backend.app.db.connection import MIGRATIONS_DIR, connect
from backend.app.db.migrate import apply_migrations

H = "a" * 64


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (60000, 20000)")
    return db


def add(db: sqlite3.Connection, **over: object) -> None:
    row: dict[str, object] = {
        "sequence": 1, "application_id": 1, "decision_id": None, "stage": "decision", "payload": "{}",
        "payload_hash": H, "previous_hash": GENESIS_HASH, "record_hash": "b" * 64,
    }
    row.update(over)
    cols = ", ".join(row)
    db.execute(f"INSERT INTO audit_event({cols}) VALUES ({', '.join('?' for _ in row)})", tuple(row.values()))


class SchemaTests(unittest.TestCase):
    def test_migration_creates_the_table_and_applies_once(self) -> None:
        db = connect(":memory:")
        expected = sorted(p.name for p in MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
        self.assertIn("0006_audit_event.sql", expected)
        self.assertEqual(apply_migrations(db), expected)
        self.assertEqual(apply_migrations(db), [])
        self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0], 0)

    def test_a_valid_event_is_stored_for_every_stage(self) -> None:
        db = fresh()
        previous = GENESIS_HASH
        for i, stage in enumerate(Stage, start=1):
            record = f"{i:064x}"
            payload_hash = f"{i + 100:064x}"
            add(db, sequence=i, stage=stage.value, previous_hash=previous, record_hash=record,
                payload_hash=payload_hash)
            previous = record
        self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0], len(Stage))

    def test_bad_rows_are_refused(self) -> None:
        db = fresh()
        cases: list[dict[str, object]] = [
            {"stage": "unknown"}, {"sequence": 0}, {"payload": "not json"}, {"payload": "[]"},
            {"payload_hash": "abc"}, {"previous_hash": "abc"}, {"record_hash": "abc"},
            {"application_id": 99}, {"decision_id": 99},
            {"previous_hash": H},  # the first event must follow the genesis value
        ]
        for over in cases:
            with self.assertRaises(sqlite3.IntegrityError, msg=str(over)):
                add(db, **over)

    def test_sequence_previous_hash_and_record_hash_are_unique_so_the_chain_cannot_fork(self) -> None:
        db = fresh()
        add(db)
        with self.assertRaises(sqlite3.IntegrityError):
            add(db, record_hash="c" * 64)  # same sequence 1
        with self.assertRaises(sqlite3.IntegrityError):
            add(db, sequence=2, previous_hash=GENESIS_HASH, record_hash="d" * 64)  # same previous hash
        with self.assertRaises(sqlite3.IntegrityError):
            add(db, sequence=2, previous_hash="b" * 64, record_hash="b" * 64)  # same record hash

    def test_events_cannot_be_updated_or_deleted(self) -> None:
        db = fresh()
        add(db)
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("UPDATE audit_event SET stage = 'rules'")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
            db.execute("DELETE FROM audit_event")


class ModelTests(unittest.TestCase):
    def test_models_reject_unknown_stages_extra_fields_and_bad_hashes(self) -> None:
        with self.assertRaises(ValidationError):
            NewAuditEvent(stage="nope", payload={})
        with self.assertRaises(ValidationError):
            NewAuditEvent(stage=Stage.RULES, payload={}, free_text="x")  # type: ignore[call-arg]
        base: dict[str, Any] = {"id": 1, "sequence": 1, "stage": Stage.RULES, "payload": {}, "created_at": "t",
                "payload_hash": H, "previous_hash": GENESIS_HASH, "record_hash": H}
        self.assertEqual(AuditEvent(**base).sequence, 1)
        for bad in ({"record_hash": "XYZ"}, {"payload_hash": "A" * 64}, {"sequence": 0}):
            with self.assertRaises(ValidationError, msg=str(bad)):
                AuditEvent(**{**base, **bad})

    def test_the_genesis_value_is_64_zeros(self) -> None:
        self.assertEqual(GENESIS_HASH, "0" * 64)


if __name__ == "__main__":
    unittest.main()
