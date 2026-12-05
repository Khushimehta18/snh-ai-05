import json
import tempfile
import unittest
from pathlib import Path

from backend.app.decision.models import Outcome
from backend.app.policy.config import DEFAULT_CONFIG_PATH, PolicyConfig, PolicyConfigError, load_config
from backend.app.policy.rules import (
    REGISTRY,
    RuleInput,
    evaluate_all,
    kind_of,
    loan_to_income,
    min_income,
    required_documents,
)

CFG = load_config()


def write(content: str) -> str:
    d = tempfile.mkdtemp()
    path = Path(d) / "p.json"
    path.write_text(content)
    return str(path)


class ConfigTests(unittest.TestCase):
    def test_packaged_config_loads_and_is_marked_as_a_proposal(self) -> None:
        self.assertEqual(CFG.version, "rules-v1")
        self.assertIn("proposal", CFG.status)
        self.assertIn("not measured", CFG.basis)
        self.assertEqual(CFG.required_documents, ("payslip", "bank_statement", "id_document"))

    def test_invalid_configs_fail_loudly(self) -> None:
        good = json.loads(DEFAULT_CONFIG_PATH.read_text())
        bad_cases = [
            {**good, "max_loan_to_income": 0},
            {**good, "min_income": -1},
            {**good, "version": ""},
            {**good, "required_documents": []},
            {**good, "required_documents": ["payslip", "payslip"]},
            {**good, "surprise": 1},
            {k: v for k, v in good.items() if k != "status"},
        ]
        for case in bad_cases:
            with self.assertRaises(PolicyConfigError, msg=str(case)):
                load_config(write(json.dumps(case)))
        for text in ("not json", ""):
            with self.assertRaises(PolicyConfigError):
                load_config(write(text))
        with self.assertRaisesRegex(PolicyConfigError, "cannot read"):
            load_config("/no/such/file.json")

    def test_thresholds_come_from_the_file_not_from_code(self) -> None:
        strict = PolicyConfig.model_validate({**CFG.model_dump(), "max_loan_to_income": 0.1})
        data = RuleInput(stated_income=60000, requested_amount=20000)
        self.assertEqual(loan_to_income(data, CFG).outcome, Outcome.PASS)
        self.assertEqual(loan_to_income(data, strict).outcome, Outcome.FAIL)


class RuleTests(unittest.TestCase):
    def test_loan_to_income_at_below_and_above_the_limit(self) -> None:
        limit = CFG.max_loan_to_income
        for amount, expected in ((29999, Outcome.PASS), (60000 * limit, Outcome.PASS), (30001, Outcome.FAIL)):
            r = loan_to_income(RuleInput(stated_income=60000, requested_amount=amount), CFG)
            self.assertEqual(r.outcome, expected, amount)
        r = loan_to_income(RuleInput(stated_income=60000, requested_amount=45000), CFG)
        self.assertEqual(r.inputs["ratio"], 0.75)
        self.assertEqual(r.rule_version, "rules-v1")

    def test_min_income_at_below_and_above_the_minimum(self) -> None:
        cases = ((CFG.min_income - 1, Outcome.FAIL), (CFG.min_income, Outcome.PASS), (CFG.min_income + 1, Outcome.PASS))
        for income, expected in cases:
            result = min_income(RuleInput(stated_income=income, requested_amount=1), CFG)
            self.assertEqual(result.outcome, expected, income)

    def test_required_documents(self) -> None:
        ok = required_documents(RuleInput(stated_income=1, requested_amount=1), CFG)
        self.assertEqual(ok.outcome, Outcome.PASS)
        missing = RuleInput(stated_income=1, requested_amount=1, missing_documents=("bank_statement",))
        miss = required_documents(missing, CFG)
        self.assertEqual(miss.outcome, Outcome.FAIL)
        self.assertEqual(miss.inputs["missing"], ["bank_statement"])
        self.assertIn("bank_statement", miss.explanation)

    def test_inputs_are_validated(self) -> None:
        for income, amount in ((0, 1), (1, -1)):
            with self.assertRaises(ValueError):
                RuleInput(stated_income=income, requested_amount=amount)

    def test_evaluate_all_returns_every_result_in_registry_order(self) -> None:
        results = evaluate_all(RuleInput(stated_income=60000, requested_amount=20000), CFG)
        self.assertEqual([r.rule_id for r in results], [r.id for r in REGISTRY])
        self.assertTrue(all(r.outcome is Outcome.PASS for r in results))

    def test_kinds(self) -> None:
        self.assertEqual(kind_of("required_documents"), "completeness")
        self.assertEqual((kind_of("loan_to_income"), kind_of("min_income")), ("hard", "hard"))
        with self.assertRaises(KeyError):
            kind_of("nope")

    def test_rules_never_see_text(self) -> None:
        # the only inputs are numbers, document type names and finding kinds
        fields = {"stated_income", "requested_amount", "missing_documents", "high_conflicts", "stale_documents"}
        self.assertEqual(set(RuleInput.model_fields), fields)


if __name__ == "__main__":
    unittest.main()
