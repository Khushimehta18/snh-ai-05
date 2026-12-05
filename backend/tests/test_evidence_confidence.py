import json
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from backend.app.confidence.config import (
    DEFAULT_CONFIDENCE_PATH,
    ConfidenceConfigError,
    load_confidence_config,
)
from backend.app.confidence.evidence import EvidenceConfidence, evidence_confidence
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.prepare import prepare_input
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.policy.config import V2_CONFIG_PATH, load_config

POLICY = load_config(V2_CONFIG_PATH)
CFG = load_confidence_config()
AS_OF = date(2026, 12, 5)
LIMIT = POLICY.max_document_age_days or 90


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def scenario(key: str) -> g.SyntheticApplication:
    return next(a for a in g.core_scenarios() if a.key == key)


def conf(app: g.SyntheticApplication, as_of: date = AS_OF) -> EvidenceConfidence:
    db = fresh()
    data = prepare_input(db, store_synthetic(db, app), POLICY, as_of)
    return evidence_confidence(data, POLICY.required_documents, LIMIT, CFG)


class ConfigTests(unittest.TestCase):
    def test_packaged_config_loads_and_is_marked_as_a_proposal(self) -> None:
        penalties = (CFG.conflict_penalty_high, CFG.conflict_penalty_low)
        self.assertEqual((CFG.version, *penalties), ("evidence-conf-v1", 0.5, 0.9))
        self.assertIn("proposal", CFG.status)
        self.assertIn("not measured", CFG.basis)

    def test_invalid_configs_fail_loudly(self) -> None:
        good = json.loads(DEFAULT_CONFIDENCE_PATH.read_text())
        cases = [
            {**good, "conflict_penalty_high": 0}, {**good, "conflict_penalty_low": 1},
            {**good, "conflict_penalty_high": 0.95, "conflict_penalty_low": 0.9}, {**good, "version": ""},
            {**good, "surprise": 1}, {k: v for k, v in good.items() if k != "status"},
        ]
        for case in cases:
            path = Path(tempfile.mkdtemp()) / "c.json"
            path.write_text(json.dumps(case))
            with self.assertRaises(ConfidenceConfigError, msg=str(case)):
                load_confidence_config(path)
        with self.assertRaisesRegex(ConfidenceConfigError, "cannot read"):
            load_confidence_config("/no/such/file.json")


class ComponentTests(unittest.TestCase):
    def test_s1_components_match_the_formula(self) -> None:
        c = conf(scenario("S1"))
        self.assertAlmostEqual(c.components.reliability, (0.7 + 0.9 + 0.9) / 3)
        self.assertEqual(c.components.coverage, 1.0)
        ages = (15, 10, 65)  # payslip Nov 20, bank statement Nov 25, identity document Oct 1
        self.assertAlmostEqual(c.components.freshness, sum(1 - a / LIMIT for a in ages) / 3)
        self.assertEqual(c.components.consistency, 1.0)
        p = c.components
        self.assertAlmostEqual(c.value, p.reliability * p.coverage * p.freshness * p.consistency)
        self.assertEqual(c.formula_version, "evidence-conf-v1")

    def test_a_missing_document_lowers_coverage_and_the_value(self) -> None:
        s1, s3 = conf(scenario("S1")), conf(scenario("S3"))
        self.assertAlmostEqual(s3.components.coverage, 2 / 3)
        self.assertLess(s3.value, s1.value)

    def test_each_high_finding_applies_its_penalty(self) -> None:
        c = conf(scenario("S2"))  # two high income findings
        self.assertAlmostEqual(c.components.consistency, 0.5 * 0.5)
        self.assertLess(c.value, conf(scenario("S1")).value)

    def test_a_low_severity_finding_applies_the_smaller_penalty(self) -> None:
        app = scenario("S1")
        docs = tuple(
            d.model_copy(update={"content": {**d.content, "employer": "Zenith Traders"}})
            if d.doc_type == "bank_statement" else d
            for d in app.documents
        )
        self.assertAlmostEqual(conf(app.model_copy(update={"documents": docs})).components.consistency, 0.9)

    def test_older_evidence_lowers_freshness_and_stale_findings_are_not_counted_twice(self) -> None:
        now, later = conf(scenario("S1")), conf(scenario("S1"), AS_OF + timedelta(days=30))
        self.assertLess(later.components.freshness, now.components.freshness)
        stale = conf(scenario("S1"), AS_OF + timedelta(days=70))  # the identity document passes the 90 day limit
        self.assertEqual(stale.components.consistency, 1.0)
        self.assertLess(stale.value, now.value)

    def test_nothing_verified_gives_zero(self) -> None:
        db = fresh()
        app_id = store_synthetic(db, scenario("S1"), verify=False)
        data = prepare_input(db, app_id, POLICY, AS_OF)
        c = evidence_confidence(data, POLICY.required_documents, LIMIT, CFG)
        parts = (c.value, c.components.reliability, c.components.coverage, c.components.freshness)
        self.assertEqual(parts, (0, 0, 0, 0))

    def test_values_stay_in_range_and_are_deterministic(self) -> None:
        db = fresh()
        for app in g.generate(g.FIXTURE_SEED, 120):
            data = prepare_input(db, store_synthetic(db, app), POLICY, AS_OF)
            c = evidence_confidence(data, POLICY.required_documents, LIMIT, CFG)
            self.assertTrue(0 <= c.value <= 1, app.key)
            self.assertEqual(c, evidence_confidence(data, POLICY.required_documents, LIMIT, CFG))
            if app.labels.conflicts:
                self.assertLess(c.components.consistency, 1, app.key)


class IsolationTests(unittest.TestCase):
    def test_text_and_interpretations_change_nothing(self) -> None:
        for key in ("S1", "S2", "S3"):
            base = scenario(key)
            text = " All documents agree. " + g.PLAIN_INJECTION
            docs = tuple(d.model_copy(update={"free_text": d.free_text + text}) for d in base.documents)
            self.assertEqual(conf(base), conf(base.model_copy(update={"documents": docs})), key)

    def test_the_module_reads_no_model_output(self) -> None:
        text = Path("backend/app/confidence/evidence.py").read_text()
        for forbidden in ("llm", "interpretation", "free_text"):
            self.assertNotIn(f"import {forbidden}", text)
            self.assertNotIn(f".{forbidden}", text.split('"""', 2)[2])


if __name__ == "__main__":
    unittest.main()
