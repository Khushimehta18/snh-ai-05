import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any
from unittest import mock

from fastapi.testclient import TestClient

from backend.app.audit.chain import list_events, verify_chain
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.confidence.models import CalibrationState
from backend.app.confidence.repository import latest_state
from backend.app.config import Settings
from backend.app.db.connection import DatabaseError, connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.feedback.config import load_outcome_rules
from backend.app.feedback.models import NewOutcome, Observed, ReportedBy
from backend.app.feedback.outcomes import ingest_outcome
from backend.app.feedback.recalibrate import apply_outcome
from backend.app.main import create_app
from backend.app.policy.config import V2_CONFIG_PATH, load_config
from backend.tests.test_decision_api import payload

CAL = load_calibrator_config()
CONF = load_confidence_config()
POLICY = load_config(V2_CONFIG_PATH)
RULES = load_outcome_rules()
AS_OF = date(2026, 12, 5)


def state(correct: int, total: int) -> CalibrationState:
    return CalibrationState(bucket="APPROVE:high", correct=correct, total=total, calibrator_version="v")


def outcome(decision_id: int, observed: str) -> NewOutcome:
    return NewOutcome(
        decision_id=decision_id, observed=Observed(observed), reported_by=ReportedBy.SIMULATED, simulated=True,
        reported_at="2026-12-06T00:00:00Z",
    )


class PureTests(unittest.TestCase):
    def test_a_first_outcome_adds_one_observation(self) -> None:
        self.assertEqual(apply_outcome(state(2, 5), None, True, "v2"), CalibrationState(
            bucket="APPROVE:high", correct=3, total=6, calibrator_version="v2"))
        self.assertEqual(apply_outcome(state(2, 5), None, False, "v2").correct, 2)

    def test_a_correction_moves_one_count_and_never_the_total(self) -> None:
        wrong_to_right = apply_outcome(state(2, 5), False, True, "v2")
        right_to_wrong = apply_outcome(state(2, 5), True, False, "v2")
        self.assertEqual((wrong_to_right.correct, wrong_to_right.total), (3, 5))
        self.assertEqual((right_to_wrong.correct, right_to_wrong.total), (1, 5))


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db = connect(":memory:")
        apply_migrations(self.db)
        self.addCleanup(self.db.close)

    def decide(self, index: int) -> int:
        app_id = store_synthetic(self.db, g.core_scenarios()[index])
        return run_decision(self.db, app_id, POLICY, POLICY, CONF, CAL, AS_OF).id

    def test_one_outcome_changes_one_bucket_by_one_observation(self) -> None:
        d = self.decide(0)  # S1 APPROVE
        result = ingest_outcome(self.db, outcome(d, "repaid"), RULES, CAL)
        rc = result.recalibration
        assert rc is not None
        self.assertEqual((rc.before_correct, rc.before_total, rc.after_correct, rc.after_total), (0, 0, 1, 1))
        self.assertTrue(rc.changed)
        latest = latest_state(self.db, rc.bucket)
        assert latest is not None
        self.assertEqual((latest.correct, latest.total, latest.calibrator_version), (1, 1, "beta-bernoulli-v1+r1"))
        self.assertTrue(verify_chain(self.db).ok)
        stages = [e.stage.value for e in list_events(self.db, decision_id=d)]
        self.assertEqual(stages[-2:], ["outcome", "recalibration"])

    def test_the_next_decision_in_the_bucket_is_calibrated_from_the_count(self) -> None:
        d = self.decide(0)
        ingest_outcome(self.db, outcome(d, "defaulted"), RULES, CAL)
        again = self.decide(0)
        sql = "SELECT bucket_correct, bucket_total FROM confidence_record WHERE decision_id = ?"
        self.assertEqual(tuple(self.db.execute(sql, (again,)).fetchone()), (0, 1))

    def test_a_repeat_report_changes_nothing(self) -> None:
        d = self.decide(0)
        first = ingest_outcome(self.db, outcome(d, "repaid"), RULES, CAL)
        before = self.db.execute("SELECT COUNT(*) FROM calibration_state").fetchone()[0]
        events = len(list_events(self.db))
        second = ingest_outcome(self.db, outcome(d, "repaid"), RULES, CAL)
        assert first.recalibration and second.recalibration
        self.assertFalse(second.recalibration.changed)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM calibration_state").fetchone()[0], before)
        self.assertEqual(len(list_events(self.db)), events + 1)  # the outcome event only, no recalibration event

    def test_a_correction_changes_the_bucket_by_the_difference_only(self) -> None:
        d = self.decide(0)
        ingest_outcome(self.db, outcome(d, "defaulted"), RULES, CAL)  # wrong: (0, 1)
        fixed = ingest_outcome(self.db, outcome(d, "repaid"), RULES, CAL)  # now right: (1, 1)
        rc = fixed.recalibration
        assert rc is not None
        self.assertEqual((rc.after_correct, rc.after_total, rc.calibrator_version), (1, 1, "beta-bernoulli-v1+r2"))
        back = ingest_outcome(self.db, outcome(d, "defaulted"), RULES, CAL).recalibration
        assert back is not None
        self.assertEqual((back.after_correct, back.after_total), (0, 1))

    def test_the_calibrator_version_changes_with_every_update(self) -> None:
        versions = []
        for index in (0, 1, 2):
            d = self.decide(index)
            observed = "repaid" if index == 0 else ("reviewer_reject" if index == 1 else None)
            if observed is None:
                continue
            rc = ingest_outcome(self.db, outcome(d, observed), RULES, CAL).recalibration
            assert rc is not None
            versions.append(rc.calibrator_version)
        self.assertEqual(versions, ["beta-bernoulli-v1+r1", "beta-bernoulli-v1+r2"])

    def test_a_decision_without_a_confidence_record_is_not_recalibrated(self) -> None:
        d = self.decide(0)
        self.db.execute("DROP TRIGGER confidence_record_no_delete")
        self.db.execute("DELETE FROM confidence_record")
        result = ingest_outcome(self.db, outcome(d, "repaid"), RULES, CAL)
        self.assertIsNone(result.recalibration)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM calibration_state").fetchone()[0], 0)

    def test_a_failure_rolls_back_the_outcome_the_state_and_the_events(self) -> None:
        d = self.decide(0)
        events = len(list_events(self.db))
        with mock.patch("backend.app.feedback.outcomes.record", side_effect=[None, sqlite3.IntegrityError("boom")]):
            with self.assertRaises(DatabaseError):
                ingest_outcome(self.db, outcome(d, "repaid"), RULES, CAL)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM outcome").fetchone()[0], 0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM calibration_state").fetchone()[0], 0)
        self.assertEqual(len(list_events(self.db)), events)


class RuleAndModelIsolationTests(unittest.TestCase):
    def test_no_rule_threshold_or_config_changes_during_a_run_of_outcomes(self) -> None:
        db = connect(":memory:")
        apply_migrations(db)
        self.addCleanup(db.close)
        before = (POLICY.model_dump(), CAL.model_dump(), CONF.model_dump(), RULES.model_dump())
        for app in g.core_scenarios()[:2]:
            d = run_decision(db, store_synthetic(db, app), POLICY, POLICY, CONF, CAL, AS_OF).id
            ingest_outcome(db, outcome(d, "repaid" if app.key == "S1" else "reviewer_reject"), RULES, CAL)
        self.assertEqual(before, (POLICY.model_dump(), CAL.model_dump(), CONF.model_dump(), RULES.model_dump()))

    def test_the_recalibration_source_does_not_read_text_or_models(self) -> None:
        text = Path("backend/app/feedback/recalibrate.py").read_text()
        for word in ("source_note", "free_text", "backend.app.llm", "interpretation"):
            self.assertNotIn(word, text.replace("nothing here reads outcome text", ""))


class ApiTests(unittest.TestCase):
    def test_the_api_returns_the_recalibration_and_the_chain_verifies(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        client = TestClient(create_app(Settings(_env_file=None, database_path=str(Path(tmp.name) / "t.db"))))
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        app_id = client.post("/applications", json=payload("S1")).json()["application_id"]
        client.post(f"/applications/{app_id}/verify")
        d = client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"}).json()["id"]
        body: dict[str, Any] = client.post(f"/decisions/{d}/outcome", json={"observed": "defaulted"}).json()
        rc = body["recalibration"]
        self.assertEqual((rc["after_correct"], rc["after_total"], rc["changed"]), (0, 1, True))
        self.assertTrue(client.get("/audit/verify").json()["ok"])
        anchor = json.loads(Path(tmp.name, "t.db.audit-head").read_text())
        self.assertGreater(anchor["sequence"], 5)


if __name__ == "__main__":
    unittest.main()
