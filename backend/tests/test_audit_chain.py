import sqlite3
import unittest

from backend.app.audit.chain import (
    append_event,
    canonical,
    head,
    list_events,
    payload_hash,
    record_hash,
    verify_chain,
)
from backend.app.audit.models import GENESIS_HASH, NewAuditEvent, Stage
from backend.app.db.connection import DatabaseError, connect
from backend.app.db.migrate import apply_migrations
from backend.app.evidence.repository import _run


def fresh(events: int = 0) -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    db.execute("INSERT INTO application(stated_income, requested_amount) VALUES (60000, 20000)")
    for i in range(events):
        append_event(db, NewAuditEvent(stage=Stage.RULES, payload={"n": i}, application_id=1))
    db.commit()
    return db


def summary(db: sqlite3.Connection) -> tuple[bool, int, int | None, str | None]:
    r = verify_chain(db)
    return r.ok, r.checked, r.first_broken_sequence, r.reason


def unguard(db: sqlite3.Connection) -> None:
    """Simulate someone with file access: drop the triggers so edits become possible."""
    db.execute("DROP TRIGGER audit_event_no_update")
    db.execute("DROP TRIGGER audit_event_no_delete")


class AppendTests(unittest.TestCase):
    def test_the_first_event_follows_genesis_and_each_event_links_to_the_one_before(self) -> None:
        db = fresh(3)
        events = list_events(db)
        self.assertEqual([e.sequence for e in events], [1, 2, 3])
        self.assertEqual(events[0].previous_hash, GENESIS_HASH)
        self.assertEqual(events[1].previous_hash, events[0].record_hash)
        self.assertEqual(events[2].previous_hash, events[1].record_hash)
        self.assertEqual(head(db), (3, events[2].record_hash))

    def test_an_empty_chain_has_the_genesis_head_and_verifies(self) -> None:
        db = fresh()
        self.assertEqual(head(db), (0, GENESIS_HASH))
        self.assertEqual(summary(db), (True, 0, None, None))

    def test_hashes_are_stable_and_ignore_key_order(self) -> None:
        self.assertEqual(payload_hash({"a": 1, "b": [1, 2]}), payload_hash({"b": [1, 2], "a": 1}))
        self.assertNotEqual(payload_hash({"a": 1}), payload_hash({"a": 2}))
        self.assertEqual(canonical({"b": 1, "a": 2}), '{"a":2,"b":1}')
        a = record_hash(GENESIS_HASH, "a" * 64, "rules", 1, 1, None)
        self.assertEqual(a, record_hash(GENESIS_HASH, "a" * 64, "rules", 1, 1, None))
        d = "a" * 64
        for changed in (
            record_hash(GENESIS_HASH, d, "rules", 2, 1, None), record_hash(GENESIS_HASH, d, "findings", 1, 1, None),
            record_hash(GENESIS_HASH, d, "rules", 1, 2, None), record_hash(GENESIS_HASH, d, "rules", 1, 1, 5),
        ):
            self.assertNotEqual(a, changed)

    def test_values_json_cannot_hold_are_refused(self) -> None:
        db = fresh()
        for bad in ({"x": float("nan")}, {"x": object()}):
            with self.assertRaises((ValueError, TypeError)):
                append_event(db, NewAuditEvent(stage=Stage.RULES, payload=bad))
        self.assertEqual(head(db), (0, GENESIS_HASH))

    def test_two_events_in_one_transaction_get_consecutive_sequences_and_a_failure_leaves_none(self) -> None:
        db = fresh()

        def two() -> None:
            append_event(db, NewAuditEvent(stage=Stage.RULES, payload={"a": 1}))
            append_event(db, NewAuditEvent(stage=Stage.DECISION, payload={"b": 2}))

        _run(db, two)
        self.assertEqual([e.sequence for e in list_events(db)], [1, 2])

        def failing() -> None:
            append_event(db, NewAuditEvent(stage=Stage.RULES, payload={"c": 3}))
            db.execute("INSERT INTO audit_event(sequence) VALUES (0)")  # violates a constraint

        with self.assertRaises(DatabaseError):
            _run(db, failing)
        self.assertEqual(head(db)[0], 2)
        self.assertTrue(verify_chain(db).ok)

    def test_list_events_filters_by_decision_and_application(self) -> None:
        db = fresh()
        db.execute(
            "INSERT INTO decision(application_id, label, reason_code, reason, rules_version, as_of, snapshot) "
            "VALUES (1, 'APPROVE', 'x', 'x', 'rules-v1', '2026-12-05', '{}')"
        )
        append_event(db, NewAuditEvent(stage=Stage.RULES, payload={}, application_id=1, decision_id=1))
        append_event(db, NewAuditEvent(stage=Stage.READ, payload={}))
        self.assertEqual(len(list_events(db)), 2)
        self.assertEqual([e.sequence for e in list_events(db, decision_id=1)], [1])
        self.assertEqual([e.sequence for e in list_events(db, application_id=1)], [1])


class TamperTests(unittest.TestCase):
    """Each case reproduces spike 2 with the triggers dropped, as an attacker with file access would."""

    def test_an_intact_chain_verifies(self) -> None:
        self.assertEqual(summary(fresh(5)), (True, 5, None, None))

    def test_a_changed_payload_is_found_at_its_sequence(self) -> None:
        db = fresh(5)
        unguard(db)
        db.execute("UPDATE audit_event SET payload = '{\"n\":99}' WHERE sequence = 3")
        r = verify_chain(db)
        self.assertEqual((r.ok, r.first_broken_sequence, r.reason, r.checked), (False, 3, "payload_changed", 2))

    def test_a_changed_payload_with_its_hash_updated_is_still_found(self) -> None:
        db = fresh(5)
        unguard(db)
        sql = "UPDATE audit_event SET payload = '{\"n\":99}', payload_hash = ? WHERE sequence = 3"
        db.execute(sql, (payload_hash({"n": 99}),))
        self.assertEqual(summary(db)[2:], (3, "payload_changed"))

    def test_a_rewritten_record_hash_breaks_the_next_link(self) -> None:
        db = fresh(5)
        unguard(db)
        sql = "SELECT previous_hash, stage, application_id, decision_id FROM audit_event WHERE sequence = 3"
        row = db.execute(sql).fetchone()
        digest = payload_hash({"n": 99})
        new_record = record_hash(row[0], digest, row[1], 3, row[2], row[3])
        db.execute(
            "UPDATE audit_event SET payload = '{\"n\":99}', payload_hash = ?, record_hash = ? WHERE sequence = 3",
            (digest, new_record),
        )
        r = verify_chain(db)
        self.assertEqual((r.ok, r.first_broken_sequence, r.reason), (False, 4, "link_broken"))

    def test_a_changed_stage_or_decision_link_is_found(self) -> None:
        for column, value in (("stage", "'findings'"), ("application_id", "NULL")):
            db = fresh(4)
            unguard(db)
            db.execute(f"UPDATE audit_event SET {column} = {value} WHERE sequence = 2")
            r = verify_chain(db)
            self.assertEqual((r.first_broken_sequence, r.reason), (2, "payload_changed"), column)

    def test_a_deleted_middle_event_is_found(self) -> None:
        db = fresh(5)
        unguard(db)
        db.execute("DELETE FROM audit_event WHERE sequence = 3")
        r = verify_chain(db)
        self.assertEqual((r.ok, r.first_broken_sequence, r.reason), (False, 3, "event_missing"))

    def test_deleting_the_first_event_is_found(self) -> None:
        db = fresh(3)
        unguard(db)
        db.execute("DELETE FROM audit_event WHERE sequence = 1")
        self.assertEqual(summary(db)[2:], (1, "event_missing"))

    def test_reordered_events_are_found(self) -> None:
        db = fresh(5)
        unguard(db)
        db.execute("UPDATE audit_event SET id = 1000 WHERE sequence = 3")  # event 3 now sorts after event 5 by id
        r = verify_chain(db)
        self.assertEqual((r.ok, r.first_broken_sequence, r.reason), (False, 4, "order_changed"))

    def test_swapped_sequence_numbers_are_found(self) -> None:
        db = fresh(5)
        unguard(db)
        db.execute("UPDATE audit_event SET sequence = 100 WHERE sequence = 2")
        db.execute("UPDATE audit_event SET sequence = 2 WHERE sequence = 3")
        db.execute("UPDATE audit_event SET sequence = 3 WHERE sequence = 100")
        r = verify_chain(db)
        self.assertFalse(r.ok)
        self.assertEqual(r.first_broken_sequence, 2)

    def test_deleting_the_newest_event_is_not_detected_here(self) -> None:
        """Known limit (spike 2): the external head hash of Issue #145 is what catches this."""
        db = fresh(5)
        unguard(db)
        db.execute("DELETE FROM audit_event WHERE sequence = 5")
        r = verify_chain(db)
        self.assertEqual((r.ok, r.checked), (True, 4))


if __name__ == "__main__":
    unittest.main()
