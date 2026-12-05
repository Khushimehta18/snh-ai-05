import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.app.confidence.calibrator import (
    band,
    bucket_for,
    decision_confidence,
    posterior_mean,
    prior,
    to_record,
    update_counts,
)
from backend.app.confidence.config import (
    DEFAULT_CALIBRATOR_PATH,
    ConfidenceConfigError,
    load_calibrator_config,
)
from backend.app.confidence.evidence import EvidenceConfidence
from backend.app.confidence.models import CalibrationState, ConfidenceComponents, NewConfidence
from backend.app.confidence.repository import append_state, latest_state
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations

CFG = load_calibrator_config()


def st(bucket: str, correct: int, total: int) -> CalibrationState:
    return CalibrationState(bucket=bucket, correct=correct, total=total, calibrator_version="v")


def ev(value: float) -> EvidenceConfidence:
    parts = ConfidenceComponents(reliability=1, coverage=1, freshness=1, consistency=1)
    return EvidenceConfidence(value=value, components=parts, formula_version="evidence-conf-v1")


class ConfigTests(unittest.TestCase):
    def test_packaged_config_is_a_marked_proposal(self) -> None:
        self.assertEqual((CFG.version, CFG.prior_strength), ("beta-bernoulli-v1", 4))
        self.assertIn("proposal", CFG.status)
        self.assertIn("not measured", CFG.basis)

    def test_invalid_configs_fail_loudly(self) -> None:
        good = json.loads(DEFAULT_CALIBRATOR_PATH.read_text())
        cases = [
            {**good, "prior_strength": 0}, {**good, "prior_floor": 0.5}, {**good, "prior_floor": 0},
            {**good, "band_low": 0.9, "band_high": 0.8}, {**good, "band_low": 0.5, "band_high": 0.5}, {**good, "x": 1},
        ]
        for case in cases:
            path = Path(tempfile.mkdtemp()) / "c.json"
            path.write_text(json.dumps(case))
            with self.assertRaises(ConfidenceConfigError, msg=str(case)):
                load_calibrator_config(path)


class MathTests(unittest.TestCase):
    def test_posterior_matches_the_exact_fractions_from_spike_4(self) -> None:
        self.assertAlmostEqual(posterior_mean(1, 1, 5, 5), 6 / 7)  # 0.857
        self.assertAlmostEqual(posterior_mean(1, 1, 44, 50), 45 / 52)  # 0.865
        self.assertEqual(posterior_mean(1, 1, 0, 0), 0.5)
        self.assertAlmostEqual(posterior_mean(3.2, 0.8, 3, 10), 6.2 / 14)

    def test_prior_has_the_evidence_confidence_as_its_mean_and_the_configured_strength(self) -> None:
        a, b = prior(0.8, CFG)
        self.assertAlmostEqual(a / (a + b), 0.8)
        self.assertAlmostEqual(a + b, CFG.prior_strength)

    def test_prior_mean_is_kept_away_from_zero_and_one(self) -> None:
        for value, expected in ((0.0, 0.05), (1.0, 0.95), (0.3, 0.3)):
            a, b = prior(value, CFG)
            self.assertAlmostEqual(a / (a + b), expected)

    def test_bands_and_buckets(self) -> None:
        got = [band(v, CFG) for v in (0.0, 0.49, 0.5, 0.79, 0.8, 1.0)]
        self.assertEqual(got, ["low", "low", "mid", "mid", "high", "high"])
        self.assertEqual(bucket_for("REFER", 0.3, CFG), "REFER:low")
        self.assertEqual(bucket_for("APPROVE", 0.9, CFG), "APPROVE:high")

    def test_update_counts_is_pure_and_counts_correct_and_wrong(self) -> None:
        s = st("b", 2, 3)
        right, wrong = update_counts(s, True, "v2"), update_counts(s, False, "v2")
        self.assertEqual((right.correct, right.total, right.calibrator_version), (3, 4, "v2"))
        self.assertEqual((wrong.correct, wrong.total), (2, 4))
        self.assertEqual((s.correct, s.total), (2, 3))


class DecisionConfidenceTests(unittest.TestCase):
    def test_with_no_outcomes_the_value_is_the_prior_and_it_is_uncalibrated(self) -> None:
        d = decision_confidence("APPROVE", ev(0.9), None, CFG)
        self.assertAlmostEqual(d.value, 0.9)
        self.assertFalse(d.calibrated)
        got = (d.bucket, d.bucket_correct, d.bucket_total, d.calibrator_version)
        self.assertEqual(got, ("APPROVE:high", 0, 0, CFG.version))
        self.assertAlmostEqual(d.prior_alpha + d.prior_beta, CFG.prior_strength)

    def test_outcomes_move_the_value_toward_the_observed_rate(self) -> None:
        none = decision_confidence("APPROVE", ev(0.9), None, CFG).value
        wrong = decision_confidence("APPROVE", ev(0.9), st("APPROVE:high", 2, 10), CFG)
        right = decision_confidence("APPROVE", ev(0.9), st("APPROVE:high", 10, 10), CFG)
        self.assertTrue(wrong.calibrated)
        self.assertLess(wrong.value, none)
        self.assertGreater(right.value, none)
        self.assertAlmostEqual(wrong.value, (3.6 + 2) / (4 + 10))

    def test_more_outcomes_weigh_more_than_the_prior(self) -> None:
        small = decision_confidence("REFER", ev(0.3), st("REFER:low", 0, 1), CFG)
        large = decision_confidence("REFER", ev(0.3), st("REFER:low", 0, 100), CFG)
        self.assertLess(large.value, small.value)
        self.assertLess(large.value, 0.02)

    def test_a_state_for_another_bucket_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            decision_confidence("APPROVE", ev(0.9), st("REFER:low", 1, 1), CFG)

    def test_values_stay_in_range(self) -> None:
        for value in (0.0, 0.2, 0.5, 0.8, 1.0):
            for correct, total in ((0, 0), (0, 5), (5, 5), (3, 7)):
                state = st(bucket_for("APPROVE", value, CFG), correct, total)
                self.assertTrue(0 <= decision_confidence("APPROVE", ev(value), state, CFG).value <= 1)

    def test_record_carries_everything_needed_to_recompute_the_value(self) -> None:
        e = ev(0.9)
        d = decision_confidence("APPROVE", e, None, CFG)
        rec = to_record(7, e, d)
        got = (rec.decision_id, rec.bucket, rec.formula_version, rec.calibrator_version)
        self.assertEqual(got, (7, "APPROVE:high", "evidence-conf-v1", CFG.version))
        again = posterior_mean(rec.prior_alpha, rec.prior_beta, rec.bucket_correct, rec.bucket_total)
        self.assertAlmostEqual(again, rec.decision_confidence)
        self.assertFalse(rec.calibrated)

    def test_a_serialised_record_reads_back_including_the_computed_flag(self) -> None:
        e = ev(0.9)
        rec = to_record(7, e, decision_confidence("APPROVE", e, None, CFG))
        again = NewConfidence.model_validate(json.loads(rec.model_dump_json()))
        self.assertEqual(again, rec)
        self.assertFalse(again.calibrated)

    def test_module_has_no_model_input(self) -> None:
        text = Path("backend/app/confidence/calibrator.py").read_text().split('"""', 2)[2]
        for word in ("llm", "interpretation", "logprob"):
            self.assertNotIn(word, text)


class RepositoryTests(unittest.TestCase):
    def fresh(self) -> sqlite3.Connection:
        db = connect(":memory:")
        apply_migrations(db)
        return db

    def test_latest_state_follows_appended_updates(self) -> None:
        db = self.fresh()
        self.assertIsNone(latest_state(db, "APPROVE:high"))
        state = st("APPROVE:high", 0, 0)
        for outcome in (True, True, False):
            state = update_counts(state, outcome, "v")
            append_state(db, state)
        latest = latest_state(db, "APPROVE:high")
        assert latest is not None
        self.assertEqual((latest.correct, latest.total), (2, 3))
        self.assertIsNone(latest_state(db, "REFER:low"))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM calibration_state").fetchone()[0], 3)


if __name__ == "__main__":
    unittest.main()
