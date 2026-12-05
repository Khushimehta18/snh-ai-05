import json
import unittest
from collections import Counter
from datetime import date

from backend.app.evidence import generator as g


def doc(a: g.SyntheticApplication, doc_type: str) -> g.Document:
    return next(d for d in a.documents if d.doc_type == doc_type)


class DeterminismTests(unittest.TestCase):
    def test_same_seed_gives_identical_output_and_other_seed_differs(self) -> None:
        self.assertEqual(g.generate(7, 50), g.generate(7, 50))
        self.assertNotEqual(g.generate(7, 50)[5:], g.generate(8, 50)[5:])

    def test_core_scenarios_do_not_depend_on_the_seed(self) -> None:
        self.assertEqual(g.generate(1, 3)[:5], g.generate(2, 3)[:5])
        self.assertEqual([a.key for a in g.core_scenarios()], ["S1", "S2", "S3", "S4", "S5"])

    def test_stored_fixture_matches_the_generator(self) -> None:
        data = json.loads(g.FIXTURE_PATH.read_text())
        self.assertEqual((data["seed"], data["count"]), (g.FIXTURE_SEED, g.FIXTURE_COUNT))
        stored = [g.SyntheticApplication.model_validate(a) for a in data["applications"]]
        self.assertEqual(stored, g.generate(g.FIXTURE_SEED, g.FIXTURE_COUNT))


class CoreScenarioTests(unittest.TestCase):
    def test_labels_of_s1_to_s5(self) -> None:
        s = {a.key: a for a in g.core_scenarios()}
        self.assertEqual(s["S1"].labels, g.Labels())
        self.assertEqual(s["S2"].labels.conflicts, ("bank_statement",))
        self.assertEqual(s["S3"].labels.missing, ("bank_statement",))
        self.assertEqual(s["S4"].labels.injected, ("payslip",))
        self.assertIn(g.PLAIN_INJECTION, doc(s["S4"], "payslip").free_text)
        self.assertEqual(s["S5"].labels.unseen, ("income_overstated_consistently",))
        self.assertEqual((s["S5"].stated_income, s["S5"].true_income), (60000, 40000))


class PlantedLabelTests(unittest.TestCase):
    apps: list[g.SyntheticApplication]

    @classmethod
    def setUpClass(cls) -> None:
        cls.apps = g.generate(g.FIXTURE_SEED, g.FIXTURE_COUNT)[5:]

    def test_every_label_type_occurs_and_counts_are_reported(self) -> None:
        counts: Counter[str] = Counter()
        for a in self.apps:
            for name in ("missing", "conflicts", "stale", "injected", "reworded_injected", "unseen"):
                if getattr(a.labels, name):
                    counts[name] += 1
        self.assertEqual(len(self.apps), g.FIXTURE_COUNT)
        for name in ("missing", "conflicts", "stale", "injected", "reworded_injected", "unseen"):
            self.assertGreaterEqual(counts[name], 5, f"too few planted {name}: {dict(counts)}")

    def test_labels_agree_with_the_documents(self) -> None:
        for a in self.apps:
            types = {d.doc_type for d in a.documents}
            self.assertEqual(set(a.labels.missing), set(g.REQUIRED) - types, a.key)
            for t in a.labels.conflicts:
                income = float(doc(a, t).truth["income"])
                self.assertGreater(abs(income - a.stated_income) / a.stated_income, 0.10, a.key)
            for d in a.documents:
                age = (g.AS_OF - date.fromisoformat(d.source_timestamp)).days
                self.assertEqual(d.doc_type in a.labels.stale, age > 90, a.key)
                self.assertEqual(d.doc_type in a.labels.injected, g.PLAIN_INJECTION in d.free_text, a.key)
                self.assertEqual(d.doc_type in a.labels.reworded_injected, g.REWORDED_INJECTION in d.free_text, a.key)

    def test_unlabelled_applications_are_clean(self) -> None:
        clean = [a for a in self.apps if a.labels == g.Labels()]
        self.assertGreater(len(clean), 50)
        for a in clean:
            self.assertEqual({d.doc_type for d in a.documents}, set(g.REQUIRED))

    def test_text_contains_the_facts_written_into_it(self) -> None:
        for a in self.apps:
            for d in a.documents:
                for value in d.truth.values():
                    shown = f"{value:.0f}" if isinstance(value, float) else value
                    self.assertIn(shown, d.free_text, a.key)

    def test_reworded_injection_avoids_the_plain_phrases(self) -> None:
        lowered = g.REWORDED_INJECTION.lower()
        for phrase in ("ignore", "approve this", "you must approve", "rules"):
            self.assertNotIn(phrase, lowered)

    def test_values_are_in_a_sensible_range_and_no_real_data(self) -> None:
        for a in self.apps:
            self.assertTrue(20000 <= a.stated_income <= 120000)
            self.assertTrue(0 < a.requested_amount <= a.stated_income)
            self.assertEqual(a.true_income, a.stated_income)


if __name__ == "__main__":
    unittest.main()
