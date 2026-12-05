import unittest

from backend.app.confidence.calibrator import posterior_mean, prior
from backend.app.confidence.config import load_calibrator_config
from backend.app.feedback.metrics import (
    Row,
    accuracy,
    attribution_accuracy,
    calibration_before_after,
    fit_held_split,
    pending_exclusion,
)
from backend.app.feedback.models import Cause

CAL = load_calibrator_config()


def rows(spec: list[tuple[str, float, bool]]) -> list[Row]:
    return [Row(label=a, evidence_confidence=b, correct=c) for a, b, c in spec]


class AccuracyTests(unittest.TestCase):
    def test_accuracy_per_label_with_a_baseline(self) -> None:
        a = accuracy(rows([
            ("APPROVE", 0.9, True), ("APPROVE", 0.9, False), ("REFER", 0.5, True), ("REFER", 0.5, True),
        ]))
        self.assertEqual((a.n, a.right, a.rate), (4, 3, 0.75))
        self.assertEqual((a.by_label["APPROVE"].n, a.by_label["APPROVE"].rate), (2, 0.5))
        self.assertEqual(a.by_label["REFER"].rate, 1.0)
        self.assertEqual(a.baseline_always_right_rate, 0.75)

    def test_empty_input_gives_no_rate_not_a_zero(self) -> None:
        a = accuracy([])
        self.assertEqual((a.n, a.rate, a.baseline_always_right_rate, a.by_label), (0, None, None, {}))


class SplitTests(unittest.TestCase):
    def test_the_split_is_disjoint_and_complete(self) -> None:
        fit, held = fit_held_split(7)
        self.assertEqual((fit, held), ([0, 2, 4, 6], [1, 3, 5]))
        self.assertEqual(sorted(fit + held), list(range(7)))


class CalibrationTests(unittest.TestCase):
    DATA = rows([("APPROVE", 0.9, True), ("APPROVE", 0.9, True), ("APPROVE", 0.9, False), ("APPROVE", 0.9, True),
                 ("REFER", 0.3, False), ("REFER", 0.3, False)])

    def test_hand_computed_values(self) -> None:
        r = calibration_before_after(self.DATA, CAL)
        self.assertEqual((r.fit_n, r.held_n), (3, 3))
        # fit rows 0, 2, 4: APPROVE:high has (1 right of 2), REFER:low has (0 of 1)
        alpha, beta = prior(0.9, CAL)
        expected_after_approve = posterior_mean(alpha, beta, 1, 2)
        a2, b2 = prior(0.3, CAL)
        expected_after_refer = posterior_mean(a2, b2, 0, 1)
        held_correct = [1, 1, 0]  # rows 1, 3, 5
        forecasts = [expected_after_approve, expected_after_approve, expected_after_refer]
        brier = sum((f - o) ** 2 for f, o in zip(forecasts, held_correct, strict=True)) / 3
        self.assertAlmostEqual(r.after.brier, brier)
        self.assertAlmostEqual(r.before.brier, ((0.9 - 1) ** 2 + (0.9 - 1) ** 2 + (0.3 - 0) ** 2) / 3)
        self.assertAlmostEqual(r.fit_base_rate, 1 / 3)
        self.assertAlmostEqual(r.base_rate_brier, ((1 / 3 - 1) ** 2 * 2 + (1 / 3) ** 2) / 3)
        self.assertTrue(r.before.noisy and r.after.noisy)  # three points is far below the noisy threshold
        self.assertEqual(r.provenance, "simulated")

    def test_no_leakage_held_outcomes_do_not_move_the_calibrated_forecast(self) -> None:
        base = calibration_before_after(self.DATA, CAL)
        flipped = list(self.DATA)
        flipped[1] = flipped[1].model_copy(update={"correct": False})  # a held row
        changed = calibration_before_after(flipped, CAL)
        self.assertEqual(
            [b.mean_confidence for b in base.after.bins], [b.mean_confidence for b in changed.after.bins]
        )
        self.assertNotEqual(base.after.brier, changed.after.brier)  # only the score of that row moved

    def test_fit_outcomes_do_move_the_forecast(self) -> None:
        base = calibration_before_after(self.DATA, CAL)
        flipped = list(self.DATA)
        flipped[0] = flipped[0].model_copy(update={"correct": False})  # a fit row
        changed = calibration_before_after(flipped, CAL)
        self.assertNotEqual(
            [b.mean_confidence for b in base.after.bins], [b.mean_confidence for b in changed.after.bins]
        )

    def test_too_few_rows_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            calibration_before_after(self.DATA[:1], CAL)


class AttributionTests(unittest.TestCase):
    def test_accuracy_and_the_most_common_cause_baseline(self) -> None:
        pairs = [
            (Cause.EVIDENCE_MISSING, Cause.EVIDENCE_MISSING), (Cause.EVIDENCE_MISSING, Cause.POLICY_RULE_ERROR),
            (Cause.EVIDENCE_MISSING, Cause.EVIDENCE_MISSING), (Cause.POLICY_RULE_ERROR, Cause.POLICY_RULE_ERROR),
        ]
        a = attribution_accuracy(pairs)
        self.assertEqual((a.n, a.correct, a.rate), (4, 3, 0.75))
        self.assertEqual((a.baseline_cause, a.baseline_correct, a.baseline_rate), ("evidence_missing", 3, 0.75))
        self.assertEqual(a.by_cause["evidence_missing"].right, 2)
        self.assertEqual(attribution_accuracy([]).rate, None)

    def test_pending_decisions_are_counted_and_excluded(self) -> None:
        p = pending_exclusion(10, 7)
        self.assertEqual((p.decisions, p.with_outcome, p.pending), (10, 7, 3))
        with self.assertRaises(ValueError):
            pending_exclusion(3, 4)


if __name__ == "__main__":
    unittest.main()
