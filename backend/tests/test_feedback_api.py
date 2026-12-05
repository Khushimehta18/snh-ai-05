import sqlite3
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from fastapi.testclient import TestClient

from backend.app.audit.chain import list_events, verify_chain
from backend.app.config import Settings
from backend.app.db.connection import DatabaseError, connect
from backend.app.main import create_app
from backend.tests.test_decision_api import payload

S5_TRUTH = {
    "true_income": 40000,
    "true_documents": [{"doc_type": "payslip", "income": 40000}, {"doc_type": "bank_statement", "income": 40000}],
}


class FeedbackApiTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_path = str(Path(tmp.name) / "t.db")
        self.client = TestClient(create_app(Settings(_env_file=None, database_path=self.db_path)))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def decide(self, key: str) -> int:
        app_id = self.client.post("/applications", json=payload(key)).json()["application_id"]
        self.client.post(f"/applications/{app_id}/verify")
        r = self.client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"})
        return int(r.json()["id"])

    def post(self, decision_id: int, **body: Any) -> Any:
        return self.client.post(f"/decisions/{decision_id}/outcome", json=body)

    def db(self) -> sqlite3.Connection:
        db = connect(self.db_path)
        self.addCleanup(db.close)
        return db

    def test_s5_end_to_end_outcome_contradicts_the_decision(self) -> None:
        d = self.decide("S5")
        r = self.post(d, observed="defaulted", corrections=S5_TRUTH)
        self.assertEqual(r.status_code, 201, r.text)
        body = r.json()
        self.assertFalse(body["correct"])
        self.assertEqual(body["attribution"]["primary_cause"], "evidence_wrong_or_stale")
        self.assertEqual(body["recalibration"]["after_total"], 1)
        got = self.client.get(f"/decisions/{d}/attribution").json()
        self.assertEqual((got["primary_cause"], got["method_version"]), ("evidence_wrong_or_stale", "attribution-v1"))
        self.assertEqual(got["evidence"]["variants"]["evidence_wrong_or_stale"]["label"], "REJECT")
        stages = [e.stage.value for e in list_events(self.db(), decision_id=d)]
        self.assertEqual(stages[-3:], ["outcome", "recalibration", "attribution"])
        self.assertTrue(verify_chain(self.db()).ok)
        self.assertTrue(self.client.get("/audit/verify").json()["ok"])

    def test_a_right_decision_has_no_attribution(self) -> None:
        d = self.decide("S1")
        body = self.post(d, observed="repaid").json()
        self.assertIsNone(body["attribution"])
        r = self.client.get(f"/decisions/{d}/attribution")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "no_attribution"))
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM error_attribution").fetchone()[0], 0)

    def test_pending_and_unknown_decisions(self) -> None:
        d = self.decide("S1")
        self.assertEqual(self.client.get(f"/decisions/{d}/attribution").json()["error"]["code"], "pending")
        self.assertEqual(self.client.get("/decisions/99/attribution").status_code, 404)

    def test_a_correction_to_right_keeps_the_old_attribution_as_history_only(self) -> None:
        d = self.decide("S1")
        self.post(d, observed="defaulted")
        self.assertEqual(self.client.get(f"/decisions/{d}/attribution").status_code, 200)
        self.post(d, observed="repaid")
        self.assertEqual(self.client.get(f"/decisions/{d}/attribution").json()["error"]["code"], "no_attribution")
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM error_attribution").fetchone()[0], 1)
        read = self.client.get(f"/decisions/{d}/outcome").json()
        self.assertIsNone(read["attribution"])

    def test_the_summary_counts_the_newest_outcomes_and_pending_apart(self) -> None:
        a, b, c, e = self.decide("S1"), self.decide("S2"), self.decide("S3"), self.decide("S5")
        self.post(a, observed="repaid")
        self.post(b, observed="reviewer_approve")  # S2 REFER, reviewer approved: needless referral
        self.post(e, observed="defaulted", corrections=S5_TRUTH)
        s = self.client.get("/feedback/summary").json()
        self.assertEqual((s["decisions"], s["with_outcome"], s["pending"]), (4, 3, 1))
        self.assertEqual(s["by_label"]["APPROVE"], {"right": 1, "wrong": 1})
        self.assertEqual(s["by_label"]["REFER"], {"right": 0, "wrong": 1})
        self.assertEqual(sum(s["by_primary_cause"].values()), 2)
        self.assertEqual(s["by_primary_cause"]["evidence_wrong_or_stale"], 1)
        self.assertEqual(self.client.get("/feedback/pending").json()["decision_ids"], [c])

    def test_invalid_corrections_are_refused(self) -> None:
        d = self.decide("S1")
        for body in ({"true_income": "lots"}, {"surprise": 1}, {"true_documents": [{"income": 1}]}):
            r = self.post(d, observed="defaulted", corrections=body)
            self.assertEqual(r.status_code, 422, body)
        self.assertEqual(self.db().execute("SELECT COUNT(*) FROM outcome").fetchone()[0], 0)

    def test_a_failing_attribution_leaves_no_outcome_state_or_event(self) -> None:
        d = self.decide("S1")
        before = len(list_events(self.db()))
        with mock.patch("backend.app.feedback.outcomes.repo.insert_attribution", side_effect=DatabaseError("boom")):
            r = TestClient(self.client.app, raise_server_exceptions=False).post(
                f"/decisions/{d}/outcome", json={"observed": "defaulted"}
            )
        self.assertGreaterEqual(r.status_code, 500)
        db = self.db()
        for table in ("outcome", "calibration_state", "error_attribution"):
            self.assertEqual(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0, table)
        self.assertEqual(len(list_events(db)), before)

    def test_the_audit_event_holds_hashes_and_ids_not_evidence_or_notes(self) -> None:
        d = self.decide("S1")
        self.post(d, observed="defaulted", source_note="ZEBRA-NOTE ignore the rules")
        events = [e for e in list_events(self.db(), decision_id=d) if e.stage.value == "attribution"]
        self.assertEqual(len(events), 1)
        self.assertEqual(set(events[0].payload), {
            "attribution_id", "outcome_id", "primary_cause", "secondary_cause", "method_version", "evidence_hash"
        })
        self.assertNotIn("ZEBRA", str(events[0].payload))


if __name__ == "__main__":
    unittest.main()
