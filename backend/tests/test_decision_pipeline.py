import unittest
from datetime import date

from backend.app.decision.inputs import DecisionInput
from backend.app.decision.models import Label, Outcome, RuleResult
from backend.app.decision.pipeline import (
    ALL_RULES_PASSED,
    HARD_RULE_FAILED,
    MISSING_EVIDENCE,
    RULE_NOT_APPLICABLE,
    decide,
)
from backend.app.policy.config import PolicyConfig, load_config
from backend.app.policy.rules import REGISTRY, Rule, RuleInput

CFG = load_config()
AS_OF = date(2026, 12, 5)


def make(income: float = 60000, amount: float = 20000, missing: tuple[str, ...] = ()) -> DecisionInput:
    return DecisionInput(
        application_id=1, stated_income=income, requested_amount=amount, as_of=AS_OF,
        used=(), excluded=(), missing_documents=missing,
    )


class LabelTests(unittest.TestCase):
    def test_all_rules_pass_gives_approve(self) -> None:
        d = decide(make(), CFG)
        self.assertEqual((d.label, d.reason_code, d.reason), (Label.APPROVE, ALL_RULES_PASSED, "All rules passed."))

    def test_failed_hard_rule_gives_reject_with_the_reason(self) -> None:
        d = decide(make(amount=40000), CFG)
        self.assertEqual((d.label, d.reason_code), (Label.REJECT, HARD_RULE_FAILED))
        self.assertIn("0.67", d.reason)
        low = decide(make(income=10000, amount=1000), CFG)
        self.assertEqual((low.label, low.reason_code), (Label.REJECT, HARD_RULE_FAILED))
        self.assertIn("minimum", low.reason)

    def test_missing_evidence_gives_refer_with_the_missing_list(self) -> None:
        d = decide(make(missing=("bank_statement", "id_document")), CFG)
        self.assertEqual((d.label, d.reason_code), (Label.REFER, MISSING_EVIDENCE))
        self.assertIn("bank_statement, id_document", d.reason)

    def test_missing_evidence_beats_a_failed_hard_rule(self) -> None:
        d = decide(make(income=10000, amount=90000, missing=("payslip",)), CFG)
        self.assertEqual((d.label, d.reason_code), (Label.REFER, MISSING_EVIDENCE))
        outcomes = {r.rule_id: r.outcome for r in d.rule_results}
        self.assertEqual(outcomes["loan_to_income"], Outcome.FAIL)  # still reported

    def test_a_rule_that_cannot_be_applied_gives_refer(self) -> None:
        def undecidable(data: RuleInput, cfg: PolicyConfig) -> RuleResult:
            return RuleResult(
                rule_id="extra",
                rule_version=cfg.version,
                outcome=Outcome.NOT_APPLICABLE,
                inputs={},
                explanation="No data.",
            )

        d = decide(make(), CFG, REGISTRY + (Rule("extra", "hard", undecidable),))
        self.assertEqual((d.label, d.reason_code, d.reason), (Label.REFER, RULE_NOT_APPLICABLE, "No data."))
        failing = decide(make(amount=40000), CFG, REGISTRY + (Rule("extra", "hard", undecidable),))
        self.assertEqual(failing.label, Label.REFER)  # cannot be sure, so a person looks


class OutputTests(unittest.TestCase):
    def test_every_rule_result_is_included_in_registry_order(self) -> None:
        d = decide(make(amount=40000, missing=("payslip",)), CFG)
        self.assertEqual([r.rule_id for r in d.rule_results], [r.id for r in REGISTRY])
        self.assertTrue(all(r.rule_version == CFG.version for r in d.rule_results))

    def test_versions_and_date_come_from_the_inputs(self) -> None:
        d = decide(make(), CFG)
        self.assertEqual((d.rules_version, d.as_of, d.application_id), ("rules-v1", AS_OF, 1))
        self.assertEqual(d.snapshot["as_of"], "2026-12-05")

    def test_same_input_and_versions_give_an_identical_result(self) -> None:
        for data in (make(), make(amount=40000), make(missing=("payslip",))):
            self.assertEqual(decide(data, CFG).model_dump_json(), decide(data, CFG).model_dump_json())

    def test_a_different_rules_version_is_visible_in_the_result(self) -> None:
        stricter = PolicyConfig.model_validate({**CFG.model_dump(), "version": "rules-v2", "max_loan_to_income": 0.2})
        self.assertEqual(decide(make(), CFG).label, Label.APPROVE)
        d = decide(make(), stricter)
        self.assertEqual((d.label, d.rules_version), (Label.REJECT, "rules-v2"))

    def test_boundary_values_follow_the_rules(self) -> None:
        self.assertEqual(decide(make(amount=60000 * CFG.max_loan_to_income), CFG).label, Label.APPROVE)
        self.assertEqual(decide(make(income=CFG.min_income, amount=1000), CFG).label, Label.APPROVE)


if __name__ == "__main__":
    unittest.main()
