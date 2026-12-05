import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.app.audit.anchor import (
    Anchor,
    AnchorConflict,
    default_anchor_path,
    read_anchor,
    refresh_after_commit,
    refresh_anchor,
    verify_with_anchor,
    write_anchor,
)
from backend.app.audit.chain import append_event, head
from backend.app.audit.models import GENESIS_HASH, NewAuditEvent, Stage
from backend.app.config import Settings
from backend.app.db.connection import DatabaseError, connect
from backend.app.db.migrate import apply_migrations
from backend.app.evidence.repository import _run


def fresh(events: int = 0) -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    for i in range(events):
        append_event(db, NewAuditEvent(stage=Stage.RULES, payload={"n": i}))
    db.commit()
    return db


def unguard(db: sqlite3.Connection) -> None:
    db.execute("DROP TRIGGER audit_event_no_update")
    db.execute("DROP TRIGGER audit_event_no_delete")


class AnchorTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "sub" / "head.json"

    def test_round_trip_and_no_temporary_file_is_left(self) -> None:
        write_anchor(self.path, Anchor(sequence=3, head_hash="a" * 64))
        self.assertEqual(read_anchor(self.path), Anchor(sequence=3, head_hash="a" * 64))
        write_anchor(self.path, Anchor(sequence=4, head_hash="b" * 64))
        self.assertEqual(read_anchor(self.path), Anchor(sequence=4, head_hash="b" * 64))
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["head.json"])

    def test_missing_and_invalid_files(self) -> None:
        self.assertIsNone(read_anchor(self.path))
        self.path.parent.mkdir(parents=True)
        for text in ("not json", '{"sequence": -1, "head_hash": "x"}', '{"sequence": 1}', "[]"):
            self.path.write_text(text)
            with self.assertRaises(ValueError, msg=text):
                read_anchor(self.path)

    def test_an_intact_chain_matches_its_anchor(self) -> None:
        db = fresh(4)
        refresh_anchor(db, self.path)
        r = verify_with_anchor(db, self.path)
        self.assertEqual((r.ok, r.status, r.database_sequence, r.anchor_sequence), (True, "ok", 4, 4))

    def test_deleting_the_newest_event_is_detected_with_the_anchor(self) -> None:
        db = fresh(5)
        refresh_anchor(db, self.path)
        unguard(db)
        db.execute("DELETE FROM audit_event WHERE sequence = 5")
        r = verify_with_anchor(db, self.path)
        self.assertEqual((r.ok, r.status, r.database_sequence, r.anchor_sequence), (False, "tail_truncated", 4, 5))
        db.execute("DELETE FROM audit_event WHERE sequence IN (3, 4)")
        self.assertEqual(verify_with_anchor(db, self.path).status, "tail_truncated")

    def test_a_rewritten_newest_event_is_a_head_mismatch(self) -> None:
        db = fresh(3)
        refresh_anchor(db, self.path)
        unguard(db)
        db.execute("UPDATE audit_event SET record_hash = ? WHERE sequence = 3", ("c" * 64,))
        self.assertEqual(verify_with_anchor(db, self.path).status, "head_mismatch")

    def test_a_missing_or_unreadable_anchor_is_never_ok(self) -> None:
        db = fresh(2)
        missing = verify_with_anchor(db, self.path)
        self.assertEqual((missing.ok, missing.status), (False, "anchor_missing"))
        self.assertEqual(verify_with_anchor(db, None).status, "anchor_missing")
        self.path.parent.mkdir(parents=True)
        self.path.write_text("garbage")
        bad = verify_with_anchor(db, self.path)
        self.assertEqual((bad.ok, bad.status), (False, "anchor_unreadable"))

    def test_an_empty_chain_without_an_anchor_has_nothing_to_anchor(self) -> None:
        self.assertEqual(verify_with_anchor(fresh(), self.path).status, "ok")

    def test_an_anchor_behind_the_database_is_reported_not_trusted(self) -> None:
        db = fresh(3)
        refresh_anchor(db, self.path)
        append_event(db, NewAuditEvent(stage=Stage.READ, payload={}))
        db.commit()  # committed, but the anchor was not refreshed (for example a crash in between)
        r = verify_with_anchor(db, self.path)
        self.assertEqual((r.ok, r.status, r.database_sequence, r.anchor_sequence), (False, "anchor_behind", 4, 3))
        refresh_anchor(db, self.path)
        self.assertTrue(verify_with_anchor(db, self.path).ok)

    def test_an_anchor_that_does_not_belong_to_the_chain_is_a_head_mismatch(self) -> None:
        db = fresh(3)
        write_anchor(self.path, Anchor(sequence=2, head_hash="d" * 64))
        self.assertEqual(verify_with_anchor(db, self.path).status, "head_mismatch")

    def test_a_rolled_back_append_does_not_change_the_anchor(self) -> None:
        db = fresh(2)
        refresh_anchor(db, self.path)
        before = read_anchor(self.path)

        def failing() -> None:
            append_event(db, NewAuditEvent(stage=Stage.RULES, payload={}))
            db.execute("INSERT INTO audit_event(sequence) VALUES (0)")

        with self.assertRaises(DatabaseError):
            _run(db, failing)
        refresh_anchor(db, self.path)  # what the caller does after a commit; here the head is still the old one
        self.assertEqual(read_anchor(self.path), before)
        self.assertEqual(head(db)[0], 2)

    def test_an_empty_chain_anchors_the_genesis_value(self) -> None:
        refresh_anchor(fresh(), self.path)
        self.assertEqual(read_anchor(self.path), Anchor(sequence=0, head_hash=GENESIS_HASH))


class RefreshTests(unittest.TestCase):
    """The anchor only moves forward along the same chain; otherwise it is left to show the difference."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "head.json"

    def test_refresh_after_removed_events_keeps_the_anchor_and_the_truncation_visible(self) -> None:
        db = fresh(5)
        refresh_anchor(db, self.path)
        unguard(db)
        db.execute("DELETE FROM audit_event WHERE sequence >= 4")
        append_event(db, NewAuditEvent(stage=Stage.READ, payload={}))  # new work after the removal, sequence 4
        db.commit()
        with self.assertRaises(AnchorConflict):
            refresh_anchor(db, self.path)
        self.assertFalse(refresh_after_commit(db, self.path))
        kept = read_anchor(self.path)
        assert kept is not None
        self.assertEqual(kept.sequence, 5)
        self.assertEqual(verify_with_anchor(db, self.path).status, "tail_truncated")

    def test_an_anchor_with_another_hash_at_the_same_sequence_is_kept(self) -> None:
        db = fresh(3)
        write_anchor(self.path, Anchor(sequence=3, head_hash="e" * 64))
        with self.assertRaises(AnchorConflict):
            refresh_anchor(db, self.path)
        self.assertEqual(verify_with_anchor(db, self.path).status, "head_mismatch")

    def test_an_anchor_that_does_not_match_the_chain_at_its_sequence_is_not_advanced(self) -> None:
        db = fresh(5)
        write_anchor(self.path, Anchor(sequence=2, head_hash="e" * 64))
        with self.assertRaises(AnchorConflict):
            refresh_anchor(db, self.path)
        self.assertEqual(read_anchor(self.path), Anchor(sequence=2, head_hash="e" * 64))

    def test_an_unreadable_anchor_is_not_overwritten(self) -> None:
        db = fresh(2)
        self.path.write_text("garbage")
        with self.assertRaises(AnchorConflict):
            refresh_anchor(db, self.path)
        self.assertEqual(self.path.read_text(), "garbage")
        self.assertEqual(verify_with_anchor(db, self.path).status, "anchor_unreadable")

    def test_a_consistent_anchor_moves_forward_and_a_same_head_is_a_no_op(self) -> None:
        db = fresh(3)
        refresh_anchor(db, self.path)
        append_event(db, NewAuditEvent(stage=Stage.READ, payload={}))
        db.commit()
        moved = refresh_anchor(db, self.path)
        assert moved is not None
        self.assertEqual(moved.sequence, 4)
        self.assertEqual(refresh_anchor(db, self.path), moved)
        self.assertTrue(verify_with_anchor(db, self.path).ok)


class PathTests(unittest.TestCase):
    def test_default_and_configured_paths(self) -> None:
        self.assertEqual(default_anchor_path("data/t.db"), Path("data/t.db.audit-head"))
        self.assertEqual(default_anchor_path("data/t.db", "/safe/head"), Path("/safe/head"))
        self.assertIsNone(default_anchor_path(":memory:"))
        self.assertIsNone(refresh_anchor(fresh(), None))

    def test_the_setting_exists_and_defaults_to_empty(self) -> None:
        self.assertEqual(Settings(_env_file=None).audit_head_path, "")
        self.assertEqual(Settings(_env_file=None, audit_head_path="/x").audit_head_path, "/x")


if __name__ == "__main__":
    unittest.main()
