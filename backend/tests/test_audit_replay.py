import sqlite3
import unittest
from datetime import date

from backend.app.audit.replay import replay
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.inputs import assemble
from backend.app.decision.models import DecisionRecord
from backend.app.decision.pipeline import decide as pure_decide
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.models import Status as EvStatus
from backend.app.evidence.models import StatusEvent
from backend.app.evidence.seed import store_synthetic
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config

V1, V2 = load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH)
POLICIES = {"rules-v1": V1, "rules-v2": V2}
CONF, CAL = load_confidence_config(), load_calibrator_config()
AS_OF = date(2026, 12, 5)


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def scenario(key: str) -> g.SyntheticApplication:
    return next(a for a in g.core_scenarios() if a.key == key)


def decide(db: sqlite3.Connection, app: g.SyntheticApplication, policy: str = "rules-v2") -> DecisionRecord:
    return run_decision(db, store_synthetic(db, app), POLICIES[policy], V2, CONF, CAL, AS_OF)


def unguard(db: sqlite3.Connection, table: str) -> None:
    db.execute(f"DROP TRIGGER {table}_no_update")
    db.execute(f"DROP TRIGGER {table}_no_delete")


class ReplayTests(unittest.TestCase):
    def test_every_core_scenario_reproduces_exactly_under_both_rules_versions(self) -> None:
        for key in ("S1", "S2", "S3", "S4", "S5"):
            for version in POLICIES:
                db = fresh()
                d = decide(db, scenario(key), version)
                r = replay(db, d.id, POLICIES)
                self.assertEqual((r.status, r.differences, r.rules_version), ("match", (), version), f"{key} {version}")

    def test_a_generated_sample_reproduces_exactly(self) -> None:
        db = fresh()
        apps = g.generate(g.FIXTURE_SEED, 60)
        for app in apps:
            d = decide(db, app)
            self.assertEqual(replay(db, d.id, POLICIES).status, "match", app.key)

    def test_replay_is_deterministic_and_writes_nothing(self) -> None:
        db = fresh()
        d = decide(db, scenario("S2"))
        before = db.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0]
        self.assertEqual(replay(db, d.id, POLICIES), replay(db, d.id, POLICIES))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM audit_event").fetchone()[0], before)

    def test_edited_stored_evidence_is_a_mismatch_naming_the_evidence(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        unguard(db, "evidence")
        db.execute("UPDATE evidence SET free_text = 'edited after the decision' WHERE id = 2")
        r = replay(db, d.id, POLICIES)
        self.assertEqual(r.status, "mismatch")
        self.assertIn("evidence_hash:2", r.differences)

    def test_edited_evidence_content_that_changes_the_outcome_names_the_decision_fields(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        self.assertEqual(d.label.value, "APPROVE")
        unguard(db, "evidence")
        sql = "UPDATE evidence SET content = json_set(content, '$.income', 20000) WHERE doc_type = 'bank_statement'"
        db.execute(sql)
        r = replay(db, d.id, POLICIES)
        self.assertEqual(r.status, "mismatch")
        self.assertTrue({"label", "reason_code"} <= set(r.differences))

    def test_an_edited_stored_decision_is_a_mismatch_and_disagrees_with_the_trace(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        unguard(db, "decision")
        db.execute("UPDATE decision SET label = 'REJECT' WHERE id = ?", (d.id,))
        r = replay(db, d.id, POLICIES)
        self.assertEqual(r.status, "mismatch")
        self.assertTrue({"label", "trace_decision"} <= set(r.differences))

    def test_evidence_rejected_after_the_decision_changes_the_input_and_is_reported(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        later = StatusEvent(evidence_id=1, status=EvStatus.REJECTED, reason="later review", actor="test")
        repo.record_status(db, later)
        r = replay(db, d.id, POLICIES)
        self.assertEqual(r.status, "mismatch")
        self.assertIn("input_hash", r.differences)

    def test_another_rules_version_is_reported_as_a_changed_version_not_a_mismatch(self) -> None:
        db = fresh()
        d = decide(db, scenario("S2"), "rules-v1")
        self.assertEqual(d.label.value, "APPROVE")
        r = replay(db, d.id, POLICIES, rules_version="rules-v2")
        self.assertEqual((r.status, r.rules_version), ("version_changed", "rules-v2"))
        self.assertTrue({"label", "reason_code", "rules_version"} <= set(r.differences))
        same = replay(db, d.id, POLICIES, rules_version="rules-v1")
        self.assertEqual(same.status, "match")

    def test_unknown_inputs_have_their_own_statuses(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        self.assertEqual(replay(db, 999, POLICIES).status, "decision_not_found")
        self.assertEqual(replay(db, d.id, POLICIES, rules_version="rules-v9").status, "rules_version_unknown")
        self.assertEqual(replay(db, d.id, {"rules-v1": V1}).status, "rules_version_unknown")

    def test_a_decision_stored_without_a_trace_has_no_trace(self) -> None:
        db = fresh()
        app_id = store_synthetic(db, scenario("S1"))
        new_id = decisions.add_decision(db, pure_decide(assemble(db, app_id, V1, AS_OF), V1))
        r = replay(db, new_id, POLICIES)
        self.assertEqual((r.status, r.differences), ("no_trace", ()))


if __name__ == "__main__":
    unittest.main()
