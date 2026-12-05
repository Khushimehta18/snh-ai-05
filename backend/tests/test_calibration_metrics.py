import unittest

from backend.app.confidence import metrics as m


class MetricTests(unittest.TestCase):
    def test_brier_matches_a_hand_computed_value(self) -> None:
        # (0.9-1)^2 + (0.8-1)^2 + (0.3-0)^2 + (0.6-0)^2 = 0.01 + 0.04 + 0.09 + 0.36 = 0.5; mean 0.125
        self.assertAlmostEqual(m.brier([0.9, 0.8, 0.3, 0.6], [1, 1, 0, 0]), 0.125)
        self.assertEqual(m.brier([1.0, 0.0], [1, 0]), 0)
        self.assertEqual(m.brier([0.0, 1.0], [1, 0]), 1)

    def test_table_counts_every_forecast_and_puts_one_in_the_last_bin(self) -> None:
        t = m.reliability_table([0.0, 0.05, 0.55, 0.95, 1.0], [0, 0, 1, 1, 1], bins=10)
        self.assertEqual([b.count for b in t], [2, 0, 0, 0, 0, 1, 0, 0, 0, 2])
        self.assertEqual((t[1].mean_confidence, t[1].accuracy), (None, None))
        self.assertAlmostEqual(t[9].mean_confidence or 0, 0.975)

    def test_ece_matches_a_hand_computed_value(self) -> None:
        # two bins of 2: confidences 0.9, 0.9 accuracy 0.5 -> gap 0.4; confidences 0.1, 0.1 accuracy 0 -> gap 0.1
        t = m.reliability_table([0.9, 0.9, 0.1, 0.1], [1, 0, 0, 0], bins=2)
        self.assertAlmostEqual(m.ece(t), 0.5 * 0.4 + 0.5 * 0.1)

    def test_perfectly_calibrated_bins_have_zero_ece(self) -> None:
        t = m.reliability_table([0.5, 0.5, 0.5, 0.5], [1, 0, 1, 0], bins=4)
        self.assertEqual(m.ece(t), 0)

    def test_resolution_and_the_baseline(self) -> None:
        r = m.report([0.9, 0.9, 0.1, 0.1], [1, 1, 0, 0], "simulated", bins=2, min_n=2)
        self.assertEqual((r.base_rate, r.baseline_brier, r.baseline_resolution), (0.5, 0.25, 0.0))
        self.assertAlmostEqual(r.resolution, 0.25)  # both bins are fully informative
        self.assertAlmostEqual(r.brier, 0.01)
        self.assertFalse(r.noisy)
        flat = m.report([0.5, 0.5, 0.5, 0.5], [1, 1, 0, 0], "simulated", bins=2, min_n=2)
        self.assertEqual(flat.resolution, 0)
        self.assertEqual(flat.brier, flat.baseline_brier)

    def test_single_bin_and_single_forecast(self) -> None:
        r = m.report([0.7], [1], "simulated", bins=1)
        self.assertEqual((r.n, r.bin_count, r.base_rate), (1, 1, 1.0))
        self.assertAlmostEqual(r.ece, 0.3)
        self.assertTrue(r.noisy)
        self.assertTrue(r.bins[0].noisy)

    def test_small_samples_are_flagged_and_large_ones_are_not(self) -> None:
        preds = [0.5] * 400
        outcomes = [i % 2 for i in range(400)]
        big = m.report(preds, outcomes, "simulated", bins=5)
        self.assertFalse(big.noisy)
        self.assertEqual((big.bins[2].count, big.bins[2].noisy), (400, False))
        self.assertTrue(m.report(preds[:50], outcomes[:50], "simulated", bins=5).noisy)

    def test_bad_input_is_refused(self) -> None:
        for args in (([], []), ([0.5], [1, 0]), ([1.5], [1]), ([0.5], [2])):
            with self.assertRaises(ValueError, msg=str(args)):
                m.brier(*args)
        with self.assertRaises(ValueError):
            m.reliability_table([0.5], [1], bins=0)


class SimulationTests(unittest.TestCase):
    def test_simulated_outcomes_say_so_and_repeat_for_a_seed(self) -> None:
        a, b = m.simulate_bernoulli(7, [0.3] * 50), m.simulate_bernoulli(7, [0.3] * 50)
        self.assertEqual(a, b)
        self.assertEqual((a.provenance, a.seed), ("simulated", 7))
        self.assertNotEqual(a, m.simulate_bernoulli(8, [0.3] * 50))
        self.assertEqual(m.simulate_correctness(1, [True]).provenance, "simulated")

    def test_bernoulli_rates_follow_the_probabilities(self) -> None:
        o = m.simulate_bernoulli(1, [0.8] * 2000).outcomes
        self.assertAlmostEqual(sum(o) / len(o), 0.8, delta=0.03)
        self.assertEqual(set(m.simulate_bernoulli(1, [0.0] * 20).outcomes), {0})

    def test_flip_rate_zero_keeps_the_oracle_and_a_report_on_calibrated_data_has_small_ece(self) -> None:
        self.assertEqual(m.simulate_correctness(3, [True, False, True], 0).outcomes, (1, 0, 1))
        with self.assertRaises(ValueError):
            m.simulate_correctness(3, [True], 1.5)
        probs = [0.2, 0.5, 0.8] * 1000
        r = m.report(probs, m.simulate_bernoulli(5, probs).outcomes, "simulated", bins=10)
        self.assertLess(r.ece, 0.03)
        self.assertEqual(r.provenance, "simulated")


if __name__ == "__main__":
    unittest.main()
