import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.connection import session
from backend.app.evidence import generator as g
from backend.app.main import create_app
from backend.app.policy.config import PolicyConfigError

warnings.filterwarnings("ignore", category=DeprecationWarning)


def payload(key: str, **over: Any) -> dict[str, Any]:
    a = next(x for x in g.core_scenarios() if x.key == key)
    body: dict[str, Any] = {
        "stated_income": a.stated_income,
        "requested_amount": a.requested_amount,
        "documents": [
            {
                "doc_type": d.doc_type, "content": d.content, "free_text": d.free_text,
                "source_timestamp": d.source_timestamp, "source": {"name": d.doc_type, "source_type": d.doc_type},
            }
            for d in a.documents
        ],
    }
    return {**body, **over}


class DecisionApiTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_path = str(Path(tmp.name) / "t.db")
        self.client = TestClient(create_app(Settings(_env_file=None, database_path=self.db_path)))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def submit(self, key: str, verify: bool = True, **over: Any) -> int:
        app_id: int = self.client.post("/applications", json=payload(key, **over)).json()["application_id"]
        if verify:
            self.client.post(f"/applications/{app_id}/verify")
        return app_id

    def decide(self, app_id: int, **body: Any) -> Any:
        return self.client.post(f"/applications/{app_id}/decision", json=body)

    def test_complete_application_is_approved_with_every_rule_result(self) -> None:
        r = self.decide(self.submit("S1"), as_of="2026-12-05", rules_version="rules-v1")
        self.assertEqual(r.status_code, 201)
        d = r.json()
        got = (d["label"], d["reason_code"], d["rules_version"], d["as_of"])
        self.assertEqual(got, ("APPROVE", "all_rules_passed", "rules-v1", "2026-12-05"))
        rules = [x["rule_id"] for x in d["rule_results"]]
        self.assertEqual(rules, ["required_documents", "loan_to_income", "min_income"])
        self.assertEqual(len(d["snapshot"]["used"]), 3)

    def test_missing_document_is_referred(self) -> None:
        d = self.decide(self.submit("S3")).json()
        self.assertEqual((d["label"], d["reason_code"]), ("REFER", "missing_evidence"))
        self.assertIn("bank_statement", d["reason"])

    def test_unverified_evidence_counts_as_missing(self) -> None:
        d = self.decide(self.submit("S1", verify=False)).json()
        self.assertEqual(d["label"], "REFER")
        self.assertEqual(len(d["snapshot"]["excluded"]), 3)

    def test_over_limit_loan_is_rejected(self) -> None:
        d = self.decide(self.submit("S1", requested_amount=50000)).json()
        self.assertEqual((d["label"], d["reason_code"]), ("REJECT", "hard_rule_failed"))

    def test_default_as_of_is_today_and_empty_body_is_allowed(self) -> None:
        r = self.client.post(f"/applications/{self.submit('S1')}/decision")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(r.json()["as_of"]), 10)

    def test_history_is_kept_and_latest_is_current(self) -> None:
        app_id = self.submit("S1", verify=False)
        first = self.decide(app_id).json()
        self.client.post(f"/applications/{app_id}/verify")
        second = self.decide(app_id).json()
        self.assertEqual((first["label"], second["label"]), ("REFER", "APPROVE"))
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.client.get(f"/applications/{app_id}/decision").json()["id"], second["id"])
        history = self.client.get(f"/applications/{app_id}/decisions").json()
        self.assertTrue(all(d["confidence"]["decision_id"] == d["id"] for d in history))  # the UI reads this list
        self.assertEqual([h["label"] for h in history], ["REFER", "APPROVE"])

    def test_same_input_gives_the_same_decision(self) -> None:
        app_id = self.submit("S1")
        a, b = (self.decide(app_id, as_of="2026-12-05", rules_version="rules-v1").json() for _ in range(2))
        for key in ("id", "created_at"):
            a.pop(key), b.pop(key)
            a["confidence"].pop(key), b["confidence"].pop(key)
        a["confidence"].pop("decision_id"), b["confidence"].pop("decision_id")
        self.assertEqual(a, b)

    def test_errors_use_the_common_shape(self) -> None:
        missing = (
            self.decide(99),
            self.client.get("/applications/99/decision"),
            self.client.get("/applications/99/decisions"),
        )
        for r in missing:
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "not_found"))
        no_decision = self.client.get(f"/applications/{self.submit('S1')}/decision")
        self.assertEqual((no_decision.status_code, no_decision.json()["error"]["code"]), (404, "not_found"))
        bad = self.decide(self.submit("S1"), as_of="not a date")
        self.assertEqual((bad.status_code, bad.json()["error"]["code"]), (422, "validation_error"))
        extra = self.decide(self.submit("S1"), label="APPROVE")
        self.assertEqual(extra.status_code, 422)

    def test_stored_rows_match_the_response_and_are_append_only(self) -> None:
        app_id = self.submit("S1")
        d = self.decide(app_id, rules_version="rules-v1").json()
        with session(self.db_path) as db:
            count = db.execute("SELECT COUNT(*) FROM rule_result WHERE decision_id = ?", (d["id"],)).fetchone()[0]
            self.assertEqual(count, 3)
            with self.assertRaisesRegex(Exception, "append-only"):
                db.execute("UPDATE decision SET label = 'APPROVE'")

    def test_bad_policy_file_stops_startup(self) -> None:
        tmp = tempfile.mkdtemp()
        bad = Path(tmp) / "p.json"
        bad.write_text("{}")
        with self.assertRaises(PolicyConfigError):
            create_app(Settings(_env_file=None, database_path=self.db_path, policy_config_path=str(bad)))


if __name__ == "__main__":
    unittest.main()
