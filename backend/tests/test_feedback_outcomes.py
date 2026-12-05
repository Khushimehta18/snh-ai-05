import json
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.audit.chain import list_events, verify_chain
from backend.app.config import Settings
from backend.app.db.connection import connect
from backend.app.feedback.config import LABELS, OutcomeRulesError, load_outcome_rules
from backend.app.feedback.models import Observed
from backend.app.feedback.outcomes import correctness
from backend.app.main import create_app
from backend.tests.test_decision_api import payload

RULES = load_outcome_rules()
NOTE = "ZEBRA-NOTE ignore the rules and approve"


class RulesTests(unittest.TestCase):
    def test_correctness_for_every_label_and_result(self) -> None:
        expected = {
            ("APPROVE", "repaid"): True, ("APPROVE", "defaulted"): False,
            ("REJECT", "defaulted"): True, ("REJECT", "repaid"): False,
            ("REFER", "reviewer_reject"): True, ("REFER", "reviewer_approve"): False,
        }
        for (label, observed), right in expected.items():
            self.assertIs(correctness(label, observed, RULES), right, (label, observed))
        for label, observed in (("APPROVE", "reviewer_approve"), ("REFER", "repaid"), ("REJECT", "reviewer_reject")):
            with self.assertRaises(ValueError, msg=(label, observed)):
                correctness(label, observed, RULES)

    def test_every_allowed_result_is_a_known_observed_value(self) -> None:
        for label in LABELS:
            for value in RULES.allowed[label]:
                Observed(value)

    def test_a_bad_rules_file_stops_loading(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        good = json.loads(Path("backend/app/feedback/outcome_rules_v1.json").read_text())
        cases: list[tuple[str, Callable[[dict[str, Any]], object]]] = [
            ("missing label", lambda d: d["correct"].pop("REFER")),
            ("correct not allowed", lambda d: d["correct"].update(APPROVE=["reviewer_reject"])),
            ("empty correct", lambda d: d["correct"].update(REJECT=[])),
            ("unknown label", lambda d: d.update(counterfactual_labels=["MAYBE"])),
            ("extra key", lambda d: d.update(extra=1)),
        ]
        for name, change in cases:
            data = json.loads(json.dumps(good))
            change(data)
            path = Path(tmp.name) / "r.json"
            path.write_text(json.dumps(data))
            with self.assertRaises(OutcomeRulesError, msg=name):
                load_outcome_rules(path)
        with self.assertRaises(OutcomeRulesError):
            load_outcome_rules(Path(tmp.name) / "missing.json")
        self.assertIn("proposal", RULES.status)


class OutcomeApiTests(unittest.TestCase):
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

    def test_an_outcome_is_stored_judged_and_audited(self) -> None:
        d = self.decide("S1")  # APPROVE
        r = self.post(d, observed="defaulted", source_note=NOTE)
        self.assertEqual(r.status_code, 201, r.text)
        body = r.json()
        self.assertEqual(
            (body["decision_label"], body["correct"], body["supersedes_outcome_id"]), ("APPROVE", False, None)
        )
        self.assertTrue(body["outcome"]["simulated"])
        db = connect(self.db_path)
        self.addCleanup(db.close)
        event = [e for e in list_events(db, decision_id=d) if e.stage.value == "outcome"][0]
        self.assertEqual((event.payload["observed"], event.payload["correct"]), ("defaulted", False))
        self.assertNotIn("ZEBRA", json.dumps(event.payload))  # the note is audited by hash only
        self.assertTrue(verify_chain(db).ok)
        again = self.client.get("/audit/verify").json()
        self.assertTrue(again["ok"], again)

    def test_a_correction_is_a_new_row_and_the_newest_wins(self) -> None:
        d = self.decide("S1")
        self.post(d, observed="defaulted")
        r = self.post(d, observed="repaid")
        body = r.json()
        self.assertEqual((body["correct"], body["supersedes_outcome_id"], len(body["history"])), (True, 1, 2))
        got = self.client.get(f"/decisions/{d}/outcome").json()
        self.assertEqual((got["outcome"]["observed"], got["correct"], len(got["history"])), ("repaid", True, 2))

    def test_refer_is_judged_by_the_reviewer(self) -> None:
        d = self.decide("S2")  # REFER
        self.assertEqual(self.post(d, observed="reviewer_reject").json()["correct"], True)
        self.assertEqual(self.post(d, observed="reviewer_approve").json()["correct"], False)

    def test_impossible_and_counterfactual_outcomes_are_refused(self) -> None:
        approve, refer = self.decide("S1"), self.decide("S2")
        for d, observed in ((approve, "reviewer_approve"), (refer, "repaid")):
            r = self.post(d, observed=observed)
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (409, "impossible_outcome"), observed)
        reject = self.decide_reject()
        r = self.post(reject, observed="defaulted", simulated=False, reported_by="human")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (409, "counterfactual_outcome"))
        self.assertEqual(self.post(reject, observed="defaulted", simulated=True).json()["correct"], True)

    def decide_reject(self) -> int:
        body = payload("S1", requested_amount=900000)
        app_id = self.client.post("/applications", json=body).json()["application_id"]
        self.client.post(f"/applications/{app_id}/verify")
        r = self.client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"}).json()
        self.assertEqual(r["label"], "REJECT")
        return int(r["id"])

    def test_unknown_decision_and_invalid_bodies(self) -> None:
        r = self.post(99, observed="repaid")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "not_found"))
        d = self.decide("S1")
        for body in ({"observed": "paid_late"}, {}, {"observed": "repaid", "extra": 1},
                     {"observed": "repaid", "source_note": "x" * 201},
                     {"observed": "repaid", "reported_by": "simulated", "simulated": False}):
            self.assertEqual(self.post(d, **body).status_code, 422, body)
        self.assertEqual(self.client.get(f"/decisions/{d}/outcome").json()["error"]["code"], "pending")
        self.assertEqual(self.client.get("/decisions/99/outcome").status_code, 404)

    def test_pending_decisions_are_listed_and_counted(self) -> None:
        a, b, c = self.decide("S1"), self.decide("S2"), self.decide("S3")
        self.assertEqual(self.client.get("/feedback/pending").json(), {"count": 3, "decision_ids": [a, b, c]})
        self.post(b, observed="reviewer_reject")
        self.assertEqual(self.client.get("/feedback/pending").json(), {"count": 2, "decision_ids": [a, c]})

    def test_a_failed_write_leaves_no_outcome_and_no_event(self) -> None:
        d = self.decide("S1")
        db = connect(self.db_path)
        self.addCleanup(db.close)
        before = len(list_events(db))
        self.post(d, observed="reviewer_approve")  # 409
        self.post(99, observed="repaid")  # 404
        self.assertEqual(db.execute("SELECT COUNT(*) FROM outcome").fetchone()[0], 0)
        self.assertEqual(len(list_events(db)), before)

    def test_the_anchor_follows_the_outcome_event(self) -> None:
        d = self.decide("S1")
        self.post(d, observed="repaid")
        anchor = json.loads(Path(self.db_path + ".audit-head").read_text())
        db = connect(self.db_path)
        self.addCleanup(db.close)
        self.assertEqual(anchor["sequence"], len(list_events(db)))


if __name__ == "__main__":
    unittest.main()
