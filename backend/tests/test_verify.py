import itertools
import sqlite3
import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.models import NewApplication, Status
from backend.app.evidence.reliability import source_for
from backend.app.evidence.verify import ACTOR, check_evidence, verify_application, verify_evidence
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)


_counter = itertools.count()


def fresh() -> tuple[sqlite3.Connection, int, int]:
    db = connect(":memory:")
    apply_migrations(db)
    app_id = repo.add_application(db, NewApplication(stated_income=60000, requested_amount=20000))
    return db, app_id, repo.add_source(db, source_for("s", "payslip"))


def add(
    db: sqlite3.Connection,
    app_id: int,
    src_id: int,
    doc_type: str = "payslip",
    content: Any = None,
    ts: str = "2026-11-20",
    text: str | None = None,
) -> int:
    """Each call stores new content (the hash ignores timestamps, so the text is made unique)."""
    content = {"income": 60000} if content is None else content
    text = f"Document {next(_counter)}" if text is None else text
    return repo.add_evidence(db, app_id, src_id, doc_type, content, ts, text)[0]


def reasons(db: sqlite3.Connection, eid: int) -> list[str]:
    ev = repo.get_evidence(db, eid)
    assert ev is not None
    return check_evidence(ev)


class RuleTests(unittest.TestCase):
    def test_valid_documents_pass(self) -> None:
        db, a, s = fresh()
        cases: list[tuple[str, dict[str, Any]]] = [
            ("payslip", {"income": 60000}),
            ("bank_statement", {"income": 5.5}),
            ("id_document", {}),
        ]
        for doc_type, content in cases:
            self.assertEqual(reasons(db, add(db, a, s, doc_type, content)), [], doc_type)

    def test_income_must_be_a_positive_number(self) -> None:
        db, a, s = fresh()
        for bad in ({}, {"income": "60000"}, {"income": -1}, {"income": 0}, {"income": True}, {"income": None}):
            self.assertTrue(any("income" in r for r in reasons(db, add(db, a, s, content=bad))), bad)

    def test_unknown_document_type_is_rejected(self) -> None:
        db, a, s = fresh()
        self.assertEqual(reasons(db, add(db, a, s, "utility_bill", {})), ["unsupported document type 'utility_bill'"])

    def test_timestamp_rules(self) -> None:
        db, a, s = fresh()
        self.assertTrue(any("after" in r for r in reasons(db, add(db, a, s, ts="2999-01-01"))))
        self.assertTrue(any("before" in r for r in reasons(db, add(db, a, s, ts="1990-01-01"))))
        self.assertTrue(any("valid" in r for r in reasons(db, add(db, a, s, ts="yesterday"))))
        self.assertEqual(reasons(db, add(db, a, s, ts="2026-11-20T09:30:00+05:30")), [])

    def test_tampered_content_fails_the_hash_check(self) -> None:
        db, a, s = fresh()
        cur = db.execute(
            "INSERT INTO evidence(application_id, source_id, doc_type, content, free_text, content_hash, "
            "source_timestamp) VALUES (?, ?, 'payslip', '{\"income\": 99999}', '', ?, '2026-11-20')",
            (a, s, "a" * 64),
        )
        evidence_id = int(cur.lastrowid or 0)
        db.execute(
            "INSERT INTO evidence_status_event(evidence_id, status, reason, actor) VALUES (?, 'raw', 'r', 'a')",
            (evidence_id,),
        )
        self.assertEqual(reasons(db, evidence_id), ["content hash does not match the stored content"])

    def test_several_failures_are_all_reported(self) -> None:
        db, a, s = fresh()
        self.assertEqual(len(reasons(db, add(db, a, s, "utility_bill", {}, ts="2999-01-01"))), 2)

    def test_free_text_never_changes_the_result(self) -> None:
        db, a, s = fresh()
        plain = reasons(db, add(db, a, s, text="Payslip."))
        injected = reasons(db, add(db, a, s, text=g.PLAIN_INJECTION))
        self.assertEqual(plain, injected)


class VerifyTests(unittest.TestCase):
    def test_verified_and_rejected_are_recorded_with_reason_and_actor_and_history_is_kept(self) -> None:
        db, a, s = fresh()
        good, bad = add(db, a, s), add(db, a, s, content={"income": -5})
        r_good, r_bad = verify_evidence(db, good), verify_evidence(db, bad)
        self.assertEqual((r_good.status, r_good.changed), (Status.VERIFIED, True))
        self.assertEqual((r_bad.status, r_bad.changed), (Status.REJECTED, True))
        self.assertIn("income", r_bad.reason)
        self.assertEqual(repo.status_history(db, good)[0][0], Status.RAW)
        self.assertEqual(repo.status_history(db, good)[1], (Status.VERIFIED, r_good.reason, ACTOR))
        ev = repo.get_evidence(db, bad)
        assert ev is not None
        self.assertEqual(ev.status, Status.REJECTED)

    def test_second_run_changes_nothing(self) -> None:
        db, a, s = fresh()
        e = add(db, a, s)
        first, second = verify_evidence(db, e), verify_evidence(db, e)
        self.assertEqual((first.changed, second.changed), (True, False))
        self.assertEqual(second.status, Status.VERIFIED)
        self.assertEqual(len(repo.status_history(db, e)), 2)

    def test_unknown_evidence_raises(self) -> None:
        db, _, _ = fresh()
        with self.assertRaises(ValueError):
            verify_evidence(db, 9)

    def test_reliability_and_basis_are_readable_on_evidence(self) -> None:
        db, a, s = fresh()
        ev = repo.get_evidence(db, add(db, a, s))
        assert ev is not None
        self.assertEqual((ev.source_name, ev.reliability), ("s", 0.7))
        self.assertIn("proposal", ev.reliability_basis.lower())

    def test_synthetic_documents_all_pass_and_no_conflict_or_staleness_is_judged(self) -> None:
        db = connect(":memory:")
        apply_migrations(db)
        flagged = 0
        for sa in g.generate(g.FIXTURE_SEED, 60):
            new_app = NewApplication(stated_income=sa.stated_income, requested_amount=sa.requested_amount)
            app_id = repo.add_application(db, new_app)
            for d in sa.documents:
                src = repo.add_source(db, source_for(d.doc_type, d.doc_type))
                repo.add_evidence(db, app_id, src, d.doc_type, dict(d.content), d.source_timestamp, d.free_text)
            results = verify_application(db, app_id)
            flagged += sum(r.status is Status.REJECTED for r in results)
        # planted conflicts, stale and missing documents are valid evidence: those are Phase 6 findings
        self.assertEqual(flagged, 0)


class VerifyApiTests(unittest.TestCase):
    def test_verify_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(Settings(_env_file=None, database_path=str(Path(tmp) / "t.db")))
            with TestClient(app) as client:
                doc = {
                    "doc_type": "payslip",
                    "content": {"income": 60000},
                    "free_text": "x",
                    "source_timestamp": "2026-11-20",
                    "source": {"name": "p", "source_type": "payslip"},
                }
                bad = {**doc, "content": {"income": -1}, "free_text": "y"}
                payload = {"stated_income": 1, "requested_amount": 1, "documents": [doc, bad]}
                r = client.post("/applications", json=payload)
                app_id = r.json()["application_id"]
                first = client.post(f"/applications/{app_id}/verify").json()
                second = client.post(f"/applications/{app_id}/verify").json()
                evidence = client.get(f"/applications/{app_id}/evidence").json()
                missing = client.post("/applications/99/verify")
        self.assertEqual([x["status"] for x in first], ["verified", "rejected"])
        self.assertEqual([x["changed"] for x in first], [True, True])
        self.assertEqual([x["changed"] for x in second], [False, False])
        self.assertEqual([e["status"] for e in evidence], ["verified", "rejected"])
        self.assertEqual(evidence[0]["reliability"], 0.7)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["error"]["code"], "not_found")


if __name__ == "__main__":
    unittest.main()
