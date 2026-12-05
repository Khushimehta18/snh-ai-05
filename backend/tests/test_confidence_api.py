import tempfile
import unittest
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.connection import session
from backend.app.main import create_app
from backend.tests.test_decision_api import payload


class ConfidenceApiTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_path = str(Path(tmp.name) / "t.db")
        self.client = TestClient(create_app(Settings(_env_file=None, database_path=self.db_path)))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def decide(self, key: str, **body: Any) -> dict[str, Any]:
        app_id = self.client.post("/applications", json=payload(key)).json()["application_id"]
        self.client.post(f"/applications/{app_id}/verify")
        r = self.client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05", **body})
        self.assertEqual(r.status_code, 201, r.text)
        return {**r.json(), "app_id": app_id}

    def test_default_is_rules_v2_and_returns_confidence(self) -> None:
        d = self.decide("S1")
        self.assertEqual((d["label"], d["rules_version"]), ("APPROVE", "rules-v2"))
        c = d["confidence"]
        self.assertEqual((c["bucket"], c["bucket_total"], c["calibrated"]), ("APPROVE:mid", 0, False))
        self.assertAlmostEqual(c["decision_confidence"], c["evidence_confidence"], places=6)
        self.assertEqual(set(c["components"]), {"reliability", "coverage", "freshness", "consistency"})
        self.assertEqual(self.client.get(f"/applications/{d['app_id']}/decision").json()["confidence"], c)

    def test_s2_is_referred_with_a_finding_and_v1_still_approves(self) -> None:
        d = self.decide("S2")
        self.assertEqual((d["label"], d["reason_code"]), ("REFER", "unresolved_conflict"))
        found = self.client.get(f"/applications/{d['app_id']}/findings").json()
        self.assertEqual({f["kind"] for f in found}, {"income_mismatch"})
        self.assertEqual(self.decide("S2", rules_version="rules-v1")["label"], "APPROVE")
        with session(self.db_path) as db:
            sql = "SELECT COUNT(*) FROM edge WHERE relation='contradicts'"
            self.assertGreater(db.execute(sql).fetchone()[0], 0)

    def test_unknown_rules_version_is_rejected(self) -> None:
        app_id = self.client.post("/applications", json=payload("S1")).json()["application_id"]
        r = self.client.post(f"/applications/{app_id}/decision", json={"rules_version": "rules-v9"})
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (422, "unknown_rules_version"))

    def test_decision_and_confidence_are_stored_together_and_append_only(self) -> None:
        d = self.decide("S1")
        with session(self.db_path) as db:
            sql = "SELECT COUNT(*) FROM confidence_record WHERE decision_id=?"
            self.assertEqual(db.execute(sql, (d["id"],)).fetchone()[0], 1)
            with self.assertRaisesRegex(Exception, "append-only"):
                db.execute("UPDATE confidence_record SET bucket='x'")

    def test_a_missing_document_lowers_confidence(self) -> None:
        low, high = (self.decide(k)["confidence"]["evidence_confidence"] for k in ("S3", "S1"))
        self.assertLess(low, high)


if __name__ == "__main__":
    unittest.main()
