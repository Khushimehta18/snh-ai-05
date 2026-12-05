import unittest
from collections import Counter
from pathlib import Path

from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence.seed import store_synthetic
from backend.app.feedback.attribute import attribute
from backend.app.feedback.config import load_outcome_rules
from backend.app.feedback.models import Cause, Observed
from backend.app.feedback.outcomes import correctness
from backend.app.feedback.simulate import (
    FLIP,
    SimulatedOutcome,
    corrections_for,
    oracle_label,
    planted_cases,
    simulate_outcome,
)
from backend.app.policy.config import V2_CONFIG_PATH, load_config

V2 = load_config(V2_CONFIG_PATH)
CONF, CAL = load_confidence_config(), load_calibrator_config()
RULES = load_outcome_rules()
S1, S2, S3, S4, S5 = g.core_scenarios()


class OracleTests(unittest.TestCase):
    def test_the_oracle_on_the_core_scenarios(self) -> None:
        self.assertEqual([oracle_label(a, V2) for a in (S1, S2, S3, S4, S5)],
                         ["APPROVE", "REFER", "REFER", "APPROVE", "REJECT"])

    def test_results_follow_the_stated_rule_without_noise(self) -> None:
        for decision, oracle_app, expected in (
            ("APPROVE", S1, Observed.REPAID), ("APPROVE", S5, Observed.DEFAULTED), ("APPROVE", S2, Observed.DEFAULTED),
            ("REJECT", S5, Observed.DEFAULTED), ("REJECT", S1, Observed.REPAID),
            ("REFER", S1, Observed.REVIEWER_APPROVE), ("REFER", S2, Observed.REVIEWER_REJECT),
        ):
            out = simulate_outcome(oracle_app, decision, V2, seed=1, flip=0.0)
            self.assertEqual((out.observed, out.flipped), (expected, False), (decision, oracle_app.key))

    def test_every_result_is_allowed_for_its_label_and_stamped_simulated(self) -> None:
        for app in g.generate(20261205, 60):
            for label in ("APPROVE", "REJECT", "REFER"):
                out = simulate_outcome(app, label, V2, seed=20261205)
                self.assertIn(out.observed.value, RULES.allowed[label])
                self.assertTrue(out.simulated)
                correctness(label, out.observed, RULES)  # does not raise


class NoiseTests(unittest.TestCase):
    def test_the_same_seed_gives_the_same_outcomes_and_another_seed_differs(self) -> None:
        apps = g.generate(7, 100)
        a = [simulate_outcome(x, "APPROVE", V2, 7) for x in apps]
        b = [simulate_outcome(x, "APPROVE", V2, 7) for x in apps]
        c = [simulate_outcome(x, "APPROVE", V2, 8) for x in apps]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_the_flip_rate_is_about_the_stated_noise(self) -> None:
        apps = g.generate(20261205, 300)
        flips = sum(simulate_outcome(x, "APPROVE", V2, 20261205).flipped for x in apps)
        self.assertEqual(flips, sum(simulate_outcome(x, "APPROVE", V2, 20261205).flipped for x in apps))
        self.assertTrue(0.05 * len(apps) < flips < 0.16 * len(apps), flips)  # 10 percent of 305, loosely
        self.assertEqual(FLIP, 0.1)

    def test_an_outcome_is_not_in_the_application_or_the_generator_labels_it_reads(self) -> None:
        self.assertIsInstance(simulate_outcome(S1, "APPROVE", V2, 1), SimulatedOutcome)
        text = Path("backend/app/feedback/simulate.py").read_text()
        self.assertNotIn("source_note", text)


class CorrectionTests(unittest.TestCase):
    def test_corrections_hold_the_true_income_and_the_missing_document(self) -> None:
        app = g.generate(7, 120)[0]
        for a in g.generate(7, 120):
            if a.labels.missing:
                app = a
                break
        c = corrections_for(app)
        self.assertEqual(c.true_income, app.true_income)
        self.assertTrue(set(app.labels.missing) <= {d.doc_type for d in c.true_documents})
        self.assertTrue(all(d.source_timestamp for d in c.true_documents))

    def test_corrections_make_s5_attributable_to_the_true_income(self) -> None:
        db = connect(":memory:")
        apply_migrations(db)
        app_id = store_synthetic(db, S5)
        run_decision(db, app_id, V2, V2, CONF, CAL, g.AS_OF)
        record = decisions.list_decisions(db, app_id)[-1]
        a = attribute(db, record, 1, "defaulted", False, corrections_for(S5), V2, V2, CAL)
        assert a is not None
        self.assertEqual(a.primary_cause, Cause.EVIDENCE_WRONG_OR_STALE)


class PlantedTests(unittest.TestCase):
    def test_every_primary_cause_the_method_can_see_has_planted_cases(self) -> None:
        counts = Counter(c.expected for c in planted_cases(20261205) if c.visible)
        self.assertEqual(set(counts), {
            Cause.EVIDENCE_MISSING, Cause.EVIDENCE_WRONG_OR_STALE, Cause.CONFLICT_UNDETECTED,
            Cause.POLICY_RULE_ERROR, Cause.OUTCOME_UNRELIABLE,
        })
        self.assertTrue(all(n >= 3 for n in counts.values()), counts)

    def test_blind_cases_exist_and_are_marked(self) -> None:
        blind = [c for c in planted_cases(20261205) if not c.visible]
        self.assertGreaterEqual(len(blind), 3)
        self.assertTrue(all(c.corrections is None for c in blind))

    def test_the_same_seed_gives_the_same_cases(self) -> None:
        self.assertEqual(planted_cases(7), planted_cases(7))
        self.assertNotEqual(planted_cases(7), planted_cases(8))

    def test_the_method_finds_the_planted_cause_of_each_visible_case_and_misses_the_blind_ones(self) -> None:
        found = missed = 0
        for case in planted_cases(20261205):
            db = connect(":memory:")
            apply_migrations(db)
            app_id = store_synthetic(db, case.app)
            run_decision(db, app_id, V2, V2, CONF, CAL, g.AS_OF)
            record = decisions.list_decisions(db, app_id)[-1]
            a = attribute(db, record, 1, case.observed, False, case.corrections, V2, V2, CAL)
            assert a is not None, case.key
            if case.visible:
                self.assertEqual(a.primary_cause, case.expected, case.key)
                found += 1
            else:
                self.assertNotEqual(a.primary_cause, case.expected, case.key)
                self.assertEqual(a.primary_cause, Cause.POLICY_RULE_ERROR, case.key)
                missed += 1
        self.assertEqual((found, missed), (len([c for c in planted_cases(20261205) if c.visible]), 4))

    def test_every_planted_case_is_a_wrong_decision_under_the_outcome_rules(self) -> None:
        for case in planted_cases(7):
            db = connect(":memory:")
            apply_migrations(db)
            app_id = store_synthetic(db, case.app)
            record = run_decision(db, app_id, V2, V2, CONF, CAL, g.AS_OF)
            self.assertFalse(correctness(record.label.value, case.observed, RULES), case.key)


if __name__ == "__main__":
    unittest.main()
