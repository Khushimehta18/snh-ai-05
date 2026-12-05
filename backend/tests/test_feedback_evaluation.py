import importlib.util
import unittest
from pathlib import Path
from types import ModuleType
from typing import Any

SCRIPT = Path("scripts/evaluate_feedback.py")


def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evaluate_feedback", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EvaluationScriptTests(unittest.TestCase):
    """The script itself: its invariants hold on one seed and a second run is identical."""

    module: ModuleType
    result: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.module = load()
        cls.result = cls.module.evaluate(7)

    def test_the_invariants_the_report_relies_on(self) -> None:
        r = self.result
        self.assertTrue(r["chain"].ok)
        self.assertTrue(r["summary_matches"])
        self.assertEqual(r["bucket_totals"], (r["rights"], r["pending"].with_outcome))
        self.assertEqual((r["pending"].decisions, r["pending"].pending), (305, 30))
        self.assertEqual((r["visible"].n, r["visible"].correct), (18, 18))
        self.assertEqual((r["blind"].n, r["blind"].correct), (4, 0))

    def test_a_second_run_gives_the_identical_report(self) -> None:
        again = self.module.evaluate(7)
        self.assertEqual(self.module.render([self.result]), self.module.render([again]))

    def test_the_report_says_simulated_and_has_a_baseline_beside_each_result(self) -> None:
        text = self.module.render([self.result])
        for needle in ("SIMULATED", "Constant fit base rate", "more common verdict", "always naming the most common"):
            self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
