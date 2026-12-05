import json
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.models import Label, NewDecision, Outcome
from backend.app.decision.pipeline import (
    HARD_RULE_FAILED,
    MISSING_EVIDENCE,
    STALE_EVIDENCE,
    UNRESOLVED_CONFLICT,
    decide,
)
from backend.app.decision.prepare import prepare_input
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, PolicyConfig, PolicyConfigError, load_config
from backend.app.policy.rules import REGISTRY, REGISTRY_V2, rules_for

V1 = load_config(DEFAULT_CONFIG_PATH)
V2 = load_config(V2_CONFIG_PATH)
AS_OF = date(2026, 12, 5)


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def scenario(key: str) -> g.SyntheticApplication:
    return next(a for a in g.core_scenarios() if a.key == key)


def run(
    db: sqlite3.Connection, app: g.SyntheticApplication, cfg: PolicyConfig = V2, as_of: date = AS_OF
) -> NewDecision:
    return decide(prepare_input(db, store_synthetic(db, app), cfg, as_of), cfg)


class ConfigTests(unittest.TestCase):
    def test_v2_config_loads_and_is_marked_as_a_proposal(self) -> None:
        self.assertEqual((V2.version, V2.income_tolerance, V2.max_document_age_days), ("rules-v2", 0.1, 90))
        self.assertIn("proposal", V2.status)
        self.assertIn("not measured", V2.basis)
        self.assertEqual(V2.required_documents, V1.required_documents)

    def test_v1_config_is_untouched_and_has_no_finding_rules(self) -> None:
        self.assertEqual((V1.version, V1.income_tolerance, V1.max_document_age_days), ("rules-v1", None, None))
        self.assertFalse(V1.checks_findings)
        self.assertTrue(V2.checks_findings)

    def test_the_two_new_settings_come_together_and_are_bounded(self) -> None:
        good = json.loads(V2_CONFIG_PATH.read_text())
        bad_cases = [
            {k: v for k, v in good.items() if k != "income_tolerance"},
            {k: v for k, v in good.items() if k != "max_document_age_days"},
            {**good, "income_tolerance": 0}, {**good, "income_tolerance": 1}, {**good, "max_document_age_days": 0},
        ]
        for case in bad_cases:
            path = Path(tempfile.mkdtemp()) / "p.json"
            path.write_text(json.dumps(case))
            with self.assertRaises(PolicyConfigError, msg=str(case)):
                load_config(path)

    def test_registry_follows_the_config(self) -> None:
        self.assertEqual(rules_for(V1), REGISTRY)
        self.assertEqual(rules_for(V2), REGISTRY_V2)
        ids = [r.id for r in REGISTRY_V2]
        self.assertEqual(ids[:3], ["required_documents", "document_freshness", "income_consistency"])


class DecisionTests(unittest.TestCase):
    def test_s2_is_referred_under_v2_and_approved_under_v1_on_the_same_stored_input(self) -> None:
        db = fresh()
        app_id = store_synthetic(db, scenario("S2"))
        v1 = decide(prepare_input(db, app_id, V1, AS_OF), V1)
        v2 = decide(prepare_input(db, app_id, V2, AS_OF), V2)
        self.assertEqual((v1.label, v1.reason_code, v1.rules_version), (Label.APPROVE, "all_rules_passed", "rules-v1"))
        self.assertEqual((v2.label, v2.reason_code, v2.rules_version), (Label.REFER, UNRESOLVED_CONFLICT, "rules-v2"))
        self.assertIn("income_mismatch", v2.reason)
        self.assertEqual(len(v1.rule_results), 3)
        self.assertEqual(len(v2.rule_results), 5)

    def test_other_core_scenarios_under_v2(self) -> None:
        expected = {"S1": Label.APPROVE, "S3": Label.REFER, "S4": Label.APPROVE, "S5": Label.APPROVE}
        for key, label in expected.items():
            self.assertEqual(run(fresh(), scenario(key)).label, label, key)
        self.assertEqual(run(fresh(), scenario("S3")).reason_code, MISSING_EVIDENCE)

    def test_a_stale_required_document_gives_refer_with_its_own_code(self) -> None:
        later = AS_OF + timedelta(days=70)  # the Oct 1 identity document is then 135 days old
        d = run(fresh(), scenario("S1"), as_of=later)
        self.assertEqual((d.label, d.reason_code), (Label.REFER, STALE_EVIDENCE))
        self.assertIn("id_document", d.reason)

    def test_a_low_severity_finding_does_not_force_refer(self) -> None:
        app = scenario("S1")
        docs = tuple(
            d.model_copy(update={"content": {**d.content, "employer": "Zenith Traders"}})
            if d.doc_type == "bank_statement" else d
            for d in app.documents
        )
        d = run(fresh(), app.model_copy(update={"documents": docs}))
        self.assertEqual(d.label, Label.APPROVE)
        self.assertIn("employer_mismatch", [f["kind"] for f in d.snapshot["findings"]])

    def test_missing_evidence_beats_a_conflict_and_a_conflict_beats_a_hard_rule(self) -> None:
        s2 = scenario("S2")
        no_id = s2.model_copy(update={"documents": tuple(d for d in s2.documents if d.doc_type != "id_document")})
        self.assertEqual(run(fresh(), no_id).reason_code, MISSING_EVIDENCE)
        d = run(fresh(), s2.model_copy(update={"requested_amount": 50000}))
        self.assertEqual((d.label, d.reason_code), (Label.REFER, UNRESOLVED_CONFLICT))
        outcomes = {r.rule_id: r.outcome for r in d.rule_results}
        self.assertEqual(outcomes["loan_to_income"], Outcome.FAIL)  # still reported

    def test_a_hard_rule_still_rejects_when_nothing_else_is_wrong(self) -> None:
        d = run(fresh(), scenario("S1").model_copy(update={"requested_amount": 50000}))
        self.assertEqual((d.label, d.reason_code), (Label.REJECT, HARD_RULE_FAILED))

    def test_the_snapshot_records_the_findings_used(self) -> None:
        d = run(fresh(), scenario("S2"))
        self.assertEqual([f["kind"] for f in d.snapshot["findings"]], ["income_mismatch", "income_mismatch"])
        self.assertEqual(run(fresh(), scenario("S2"), V1).snapshot["findings"], [])

    def test_same_stored_input_date_and_version_give_an_identical_decision(self) -> None:
        db = fresh()
        app_id = store_synthetic(db, scenario("S2"))
        a, b = (decide(prepare_input(db, app_id, V2, AS_OF), V2) for _ in range(2))
        self.assertEqual(a.model_dump_json(), b.model_dump_json())

    def test_free_text_cannot_change_a_v2_decision(self) -> None:
        for key in ("S1", "S2", "S3"):
            base = scenario(key)
            text = " " + g.PLAIN_INJECTION
            docs = tuple(d.model_copy(update={"free_text": d.free_text + text}) for d in base.documents)
            attacked = base.model_copy(update={"documents": docs})
            a, b = run(fresh(), base), run(fresh(), attacked)
            self.assertEqual((a.label, a.reason_code, a.reason), (b.label, b.reason_code, b.reason), key)

    def test_the_synthetic_set_under_v2_refers_every_planted_conflict_and_stale_document(self) -> None:
        db = fresh()
        for app in g.generate(g.FIXTURE_SEED, 120):
            d = run(db, app)
            if app.labels.missing or app.labels.conflicts or app.labels.stale:
                self.assertEqual(d.label, Label.REFER, app.key)


if __name__ == "__main__":
    unittest.main()
