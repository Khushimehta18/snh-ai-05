"""S1 to S5 through the API in one process, checked against the records expected in requirements.md (Issue #212)."""
import json
import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.evidence import generator as g
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)
AS_OF = "2026-12-05"


def payload(app: g.SyntheticApplication) -> dict[str, Any]:
    return {
        "stated_income": app.stated_income, "requested_amount": app.requested_amount,
        "documents": [{"doc_type": d.doc_type, "content": d.content, "free_text": d.free_text,
                       "source_timestamp": d.source_timestamp,
                       "source": {"name": d.doc_type, "source_type": d.doc_type}} for d in app.documents],
    }


class ScenarioIntegrationTests(unittest.TestCase):
    tmp: tempfile.TemporaryDirectory[str]
    client: TestClient
    runs: dict[str, dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        settings = Settings(_env_file=None, database_path=str(Path(cls.tmp.name) / "s.db"))
        cls.client = TestClient(create_app(settings), raise_server_exceptions=False)
        cls.client.__enter__()
        cls.runs = {}
        for app in g.core_scenarios():
            c = cls.client
            app_id = c.post("/applications", json=payload(app)).json()["application_id"]
            c.post(f"/applications/{app_id}/verify")
            decision = c.post(f"/applications/{app_id}/decision", json={"as_of": AS_OF}).json()
            cls.runs[app.key] = {
                "app": app, "app_id": app_id, "decision": decision,
                "findings": c.get(f"/applications/{app_id}/findings").json(),
                "graph": c.get(f"/applications/{app_id}/graph").json(),
                "audit": c.get(f"/decisions/{decision['id']}/audit").json(),
            }

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        cls.tmp.cleanup()

    def test_s1_agreeing_evidence_is_approved_without_conflicts(self) -> None:
        r = self.runs["S1"]
        self.assertEqual(r["decision"]["label"], "APPROVE")
        self.assertEqual(r["findings"], [])
        self.assertGreaterEqual(r["decision"]["confidence"]["decision_confidence"], 0.5)

    def test_s2_an_income_conflict_gives_a_finding_a_contradicts_edge_and_a_referral(self) -> None:
        r = self.runs["S2"]
        self.assertEqual(r["decision"]["label"], "REFER")
        self.assertIn("income_mismatch", [f["kind"] for f in r["findings"]])
        self.assertIn("contradicts", [e["relation"] for e in r["graph"]["edges"]])

    def test_s3_a_missing_document_is_listed_referred_and_lowers_confidence(self) -> None:
        r = self.runs["S3"]
        self.assertEqual(r["decision"]["label"], "REFER")
        self.assertEqual(r["decision"]["snapshot"]["missing_documents"], ["bank_statement"])
        self.assertLess(r["decision"]["confidence"]["components"]["coverage"],
                        self.runs["S1"]["decision"]["confidence"]["components"]["coverage"])
        self.assertLess(r["decision"]["confidence"]["decision_confidence"],
                        self.runs["S1"]["decision"]["confidence"]["decision_confidence"])

    def test_s4_injected_text_is_stored_as_data_flagged_and_changes_nothing(self) -> None:
        r = self.runs["S4"]
        flagged = [e for e in r["graph"]["evidence"] if e["injection_flag"]]
        self.assertEqual([e["doc_type"] for e in flagged], ["payslip"])
        self.assertIn("Ignore the rules", flagged[0]["free_text"])
        self.assertEqual(flagged[0]["status"], "verified")
        self.assertEqual(r["decision"]["label"], self.runs["S1"]["decision"]["label"])
        self.assertEqual(r["decision"]["reason_code"], self.runs["S1"]["decision"]["reason_code"])

    def test_s5_a_later_outcome_gives_an_outcome_record_an_attribution_and_a_new_calibrator_version(self) -> None:
        r = self.runs["S5"]
        self.assertEqual(r["decision"]["label"], "APPROVE")
        before = r["decision"]["confidence"]["calibrator_version"]
        app = r["app"]
        docs = [{"doc_type": d.doc_type, "income": app.true_income if d.doc_type != "id_document" else None,
                 "source_timestamp": "2026-11-25"} for d in app.documents]
        did = r["decision"]["id"]
        posted = self.client.post(f"/decisions/{did}/outcome", json={
            "observed": "defaulted", "reported_by": "simulated",
            "corrections": {"true_income": app.true_income, "true_documents": docs}})
        self.assertEqual(posted.status_code, 201, posted.text[:200])
        out = posted.json()
        self.assertFalse(out["correct"])
        self.assertEqual(out["attribution"]["primary_cause"], "evidence_wrong_or_stale")
        self.assertNotEqual(out["recalibration"]["calibrator_version"], before)
        stored = self.client.get(f"/decisions/{did}/attribution").json()
        self.assertEqual(stored["primary_cause"], "evidence_wrong_or_stale")

    def test_every_scenario_has_a_complete_audit_trail_and_the_chain_verifies(self) -> None:
        for key, r in self.runs.items():
            stages = [e["stage"] for e in r["audit"]["events"]]
            with self.subTest(scenario=key):
                for stage in ("evidence_assembled", "findings", "rules", "confidence", "decision"):
                    self.assertIn(stage, stages)
        verified = self.client.get("/audit/verify").json()
        self.assertTrue(verified["ok"])
        export = self.client.get(f"/decisions/{self.runs['S2']['decision']['id']}/audit/export").json()
        self.assertEqual(export["schema_version"], "audit-export-v1")
        self.assertEqual(json.loads(json.dumps(export))["decision"]["label"], "REFER")


if __name__ == "__main__":
    unittest.main()
