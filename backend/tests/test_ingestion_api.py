import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any
from unittest import mock

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.connection import DatabaseError, connect, session
from backend.app.evidence import repository as repo
from backend.app.evidence.models import IngestDocument, NewApplication, NewSource
from backend.app.evidence.reliability import source_for
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)


def payslip(income: int = 60000, text: str = "Payslip. Acme Ltd.") -> dict[str, Any]:
    return {
        "doc_type": "payslip",
        "content": {"income": income},
        "free_text": text,
        "source_timestamp": "2026-11-20",
        "source": {"name": "Acme payroll", "source_type": "payslip"},
    }


def body(*docs: dict[str, Any]) -> dict[str, Any]:
    return {"external_ref": "A-1", "stated_income": 60000, "requested_amount": 20000, "documents": list(docs)}


class ApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_path = str(Path(self.tmp.name) / "test.db")
        self.client = TestClient(create_app(Settings(_env_file=None, database_path=self.db_path)))
        self.client.__enter__()  # runs startup, which creates the schema
        self.addCleanup(self.client.__exit__, None, None, None)


class SubmitTests(ApiTestCase):
    def test_startup_creates_the_schema(self) -> None:
        with session(self.db_path) as db:
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("evidence", names)
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_valid_submission_is_stored_and_readable_with_provenance(self) -> None:
        r = self.client.post("/applications", json=body(payslip()))
        self.assertEqual(r.status_code, 201)
        out = r.json()
        self.assertEqual(len(out["evidence"]), 1)
        self.assertTrue(out["evidence"][0]["created"])
        self.assertEqual(len(out["evidence"][0]["content_hash"]), 64)
        app_id = out["application_id"]
        self.assertEqual(self.client.get(f"/applications/{app_id}").json()["evidence_count"], 1)
        (ev,) = self.client.get(f"/applications/{app_id}/evidence").json()
        self.assertEqual(ev["status"], "raw")
        self.assertEqual(ev["content"], {"income": 60000})
        self.assertEqual(ev["source_timestamp"], "2026-11-20")
        self.assertTrue(ev["retrieved_at"].endswith("Z"))
        self.assertFalse(ev["injection_flag"])
        self.assertEqual(ev["content_hash"], out["evidence"][0]["content_hash"])

    def test_source_reliability_and_basis_are_stored_and_sources_reused(self) -> None:
        self.client.post("/applications", json=body(payslip(), payslip(50000)))
        with session(self.db_path) as db:
            rows = db.execute("SELECT name, source_type, reliability, reliability_basis FROM source").fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], 0.7)
        self.assertIn("proposal", rows[0][3].lower())

    def test_identical_content_in_one_application_is_stored_once(self) -> None:
        r = self.client.post("/applications", json=body(payslip(), payslip()))
        first, second = r.json()["evidence"]
        self.assertEqual((first["created"], second["created"]), (True, False))
        self.assertEqual(first["evidence_id"], second["evidence_id"])
        self.assertEqual(self.client.get(f"/applications/{r.json()['application_id']}").json()["evidence_count"], 1)

    def test_invalid_input_returns_the_common_error_shape(self) -> None:
        bad = [
            {**body(payslip()), "stated_income": -1},
            {**body(payslip()), "documents": []},
            {**body(payslip()), "unexpected": 1},
            body({**payslip(), "source_timestamp": "last week"}),
            body({**payslip(), "doc_type": ""}),
            body({**payslip(), "free_text": "x" * 20001}),
        ]
        for payload in bad:
            r = self.client.post("/applications", json=payload)
            self.assertEqual(r.status_code, 422, payload)
            self.assertEqual(r.json()["error"]["code"], "validation_error")
        with session(self.db_path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM application").fetchone()[0], 0)

    def test_client_cannot_set_the_injection_flag_or_status(self) -> None:
        for extra in ({"injection_flag": True}, {"status": "verified"}):
            r = self.client.post("/applications", json=body({**payslip(), **extra}))
            self.assertEqual(r.status_code, 422)

    def test_unknown_application_is_404_in_the_error_shape(self) -> None:
        for path in ("/applications/99", "/applications/99/evidence"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 404)
            self.assertEqual(r.json()["error"]["code"], "not_found")

    def test_storage_failure_is_a_500_in_the_error_shape_and_stores_nothing(self) -> None:
        with mock.patch("backend.app.evidence.repository._add_evidence", side_effect=DatabaseError("disk full")):
            r = self.client.post("/applications", json=body(payslip()))
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.json()["error"]["code"], "storage_error")
        with session(self.db_path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM application").fetchone()[0], 0)


class IngestAtomicityTests(unittest.TestCase):
    def test_failure_on_a_later_document_rolls_back_the_application_and_earlier_documents(self) -> None:
        from backend.app.db.migrate import apply_migrations

        db = connect(":memory:")
        apply_migrations(db)
        docs = [
            IngestDocument(
                doc_type="payslip", content={"i": n}, source_timestamp="2026-11-20", source=source_for("s", "payslip")
            )
            for n in (1, 2)
        ]
        real = repo._add_evidence
        calls = []

        def flaky(conn: Any, ev: Any) -> tuple[int, bool]:
            calls.append(1)
            if len(calls) == 2:
                raise DatabaseError("boom")
            return real(conn, ev)

        with mock.patch("backend.app.evidence.repository._add_evidence", flaky):
            with self.assertRaises(DatabaseError):
                repo.ingest_application(db, NewApplication(stated_income=1, requested_amount=1), docs)
        for table in ("application", "evidence", "evidence_status_event", "source"):
            self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0, table)

    def test_reliability_table_gives_proposals_with_a_basis(self) -> None:
        for kind in ("payslip", "bank_statement", "id_document", "something_else"):
            s: NewSource = source_for("n", kind)
            self.assertTrue(0 <= s.reliability <= 1)
            self.assertIn("proposal", s.reliability_basis.lower())
        self.assertGreater(source_for("n", "bank_statement").reliability, source_for("n", "payslip").reliability)


if __name__ == "__main__":
    unittest.main()
