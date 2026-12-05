import sqlite3
import unittest

from backend.app.db.connection import DatabaseError, connect
from backend.app.db.migrate import apply_migrations
from backend.app.evidence import repository as repo
from backend.app.evidence.models import (
    NewApplication,
    NewEdge,
    NewInterpretation,
    NewSource,
    Relation,
    Status,
    StatusEvent,
)


def fresh() -> tuple[sqlite3.Connection, int, int]:
    db = connect(":memory:")
    apply_migrations(db)
    app_id = repo.add_application(db, NewApplication(stated_income=60000, requested_amount=20000))
    src_id = repo.add_source(
        db, NewSource(name="payroll", source_type="payslip", reliability=0.7, reliability_basis="proposal")
    )
    return db, app_id, src_id


def payslip(db: sqlite3.Connection, app_id: int, src_id: int, income: int = 60000, text: str = "") -> tuple[int, bool]:
    return repo.add_evidence(db, app_id, src_id, "payslip", {"income": income}, "2026-11-20", free_text=text)


def new_edge(app_id: int, a: int, b: int, rel: Relation = Relation.SUPPORTS) -> NewEdge:
    return NewEdge(application_id=app_id, from_evidence_id=a, to_evidence_id=b, relation=rel, created_by="t")


class HashTests(unittest.TestCase):
    def test_hash_ignores_key_order_and_whitespace_but_not_values(self) -> None:
        a = repo.content_hash({"a": 1, "b": {"y": 2, "x": 3}}, "Paid  Nov\n2026 ")
        b = repo.content_hash({"b": {"x": 3, "y": 2}, "a": 1}, "Paid Nov 2026")
        self.assertEqual(a, b)
        self.assertEqual(len(a), 64)
        self.assertNotEqual(a, repo.content_hash({"a": 2, "b": {"y": 2, "x": 3}}, "Paid Nov 2026"))
        self.assertNotEqual(a, repo.content_hash({"a": 1, "b": {"y": 2, "x": 3}}, "Paid Dec 2026"))


class EvidenceTests(unittest.TestCase):
    def test_insert_then_read_back_with_provenance_and_raw_status(self) -> None:
        db, app_id, src_id = fresh()
        eid, created = payslip(db, app_id, src_id, text="Acme Ltd, November 2026")
        self.assertTrue(created)
        ev = repo.get_evidence(db, eid)
        assert ev is not None
        self.assertEqual((ev.application_id, ev.source_id, ev.doc_type), (app_id, src_id, "payslip"))
        self.assertEqual(ev.content, {"income": 60000})
        self.assertEqual(ev.status, Status.RAW)
        self.assertEqual(ev.source_timestamp, "2026-11-20")
        self.assertTrue(ev.retrieved_at.endswith("Z"))
        self.assertEqual(repo.list_evidence(db, app_id), [ev])
        self.assertEqual(repo.status_history(db, eid), [(Status.RAW, "ingested", "system:ingest")])

    def test_same_content_twice_stores_one_row_and_returns_the_existing_id(self) -> None:
        db, app_id, src_id = fresh()
        first, c1 = payslip(db, app_id, src_id)
        again, c2 = payslip(db, app_id, src_id)
        self.assertEqual((c1, c2, again), (True, False, first))
        self.assertEqual(len(repo.list_evidence(db, app_id)), 1)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence_status_event").fetchone()[0], 1)

    def test_same_content_in_another_application_is_separate(self) -> None:
        db, app_id, src_id = fresh()
        other = repo.add_application(db, NewApplication(stated_income=1, requested_amount=1))
        a, _ = payslip(db, app_id, src_id)
        b, created = payslip(db, other, src_id)
        self.assertTrue(created)
        self.assertNotEqual(a, b)

    def test_failed_insert_leaves_no_partial_rows(self) -> None:
        db, app_id, src_id = fresh()
        with self.assertRaises(DatabaseError):
            repo.add_evidence(db, app_id, 999, "payslip", {"income": 1}, "2026-11-20")  # unknown source
        with self.assertRaises(DatabaseError):
            repo.add_evidence(db, 999, src_id, "payslip", {"income": 1}, "2026-11-20")  # unknown application
        self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence_status_event").fetchone()[0], 0)

    def test_status_event_failure_rolls_back_the_evidence_row(self) -> None:
        db, app_id, src_id = fresh()
        db.execute("DROP TABLE evidence_status_event")
        with self.assertRaises(DatabaseError):
            payslip(db, app_id, src_id)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 0)

    def test_get_unknown_evidence_is_none(self) -> None:
        db, _, _ = fresh()
        self.assertIsNone(repo.get_evidence(db, 42))


class StatusInterpretationEdgeTests(unittest.TestCase):
    def test_current_status_is_the_latest_event_and_history_is_kept(self) -> None:
        db, app_id, src_id = fresh()
        eid, _ = payslip(db, app_id, src_id)
        repo.record_status(db, StatusEvent(evidence_id=eid, status=Status.VERIFIED, reason="checks passed", actor="t"))
        repo.record_status(db, StatusEvent(evidence_id=eid, status=Status.REJECTED, reason="later problem", actor="t"))
        ev = repo.get_evidence(db, eid)
        assert ev is not None
        self.assertEqual(ev.status, Status.REJECTED)
        self.assertEqual([h[0] for h in repo.status_history(db, eid)], [Status.RAW, Status.VERIFIED, Status.REJECTED])

    def test_interpretation_is_stored_apart_from_evidence(self) -> None:
        db, app_id, src_id = fresh()
        eid, _ = payslip(db, app_id, src_id)
        iid = repo.add_interpretation(
            db,
            NewInterpretation(
                evidence_id=eid,
                fields={"income": 60000.0},
                provider="recorded",
                model="m",
                prompt_version="v1",
                fell_back=True,
            ),
        )
        (rec,) = repo.list_interpretations(db, eid)
        self.assertEqual((rec.id, rec.fields), (iid, {"income": 60000.0}))
        self.assertEqual((rec.fell_back, rec.prompt_version), (True, "v1"))
        ev = repo.get_evidence(db, eid)
        assert ev is not None
        self.assertEqual(ev.content, {"income": 60000})  # evidence itself unchanged

    def test_edges_are_stored_and_listed_and_bad_ones_rejected(self) -> None:
        db, app_id, src_id = fresh()
        a, _ = payslip(db, app_id, src_id)
        b, _ = payslip(db, app_id, src_id, income=38000)
        other = repo.add_application(db, NewApplication(stated_income=1, requested_amount=1))
        c, _ = payslip(db, other, src_id)
        for rel in Relation:
            repo.add_edge(db, new_edge(app_id, a, b, rel))
        self.assertEqual([e.relation for e in repo.list_edges(db, app_id)], list(Relation))
        with self.assertRaises(DatabaseError):  # across applications
            repo.add_edge(db, new_edge(app_id, a, c))
        with self.assertRaises(DatabaseError):  # same edge twice
            repo.add_edge(db, new_edge(app_id, a, b))
        self.assertEqual(repo.list_edges(db, other), [])


if __name__ == "__main__":
    unittest.main()
