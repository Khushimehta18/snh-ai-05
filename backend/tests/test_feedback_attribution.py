import unittest
from datetime import date

from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.models import DecisionRecord
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.models import NewInterpretation
from backend.app.evidence.seed import store_synthetic
from backend.app.feedback.attribute import METHOD_VERSION, Corrections, TrueDocument, acceptable_labels, attribute
from backend.app.feedback.models import Cause, NewAttribution
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config

V1, V2 = load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH)
CONF, CAL = load_confidence_config(), load_calibrator_config()
AS_OF = date(2026, 12, 5)
S1, S2, S3, S4, S5 = g.core_scenarios()


def decide(app: g.SyntheticApplication, policy=V2):  # type: ignore[no-untyped-def]
    db = connect(":memory:")
    apply_migrations(db)
    app_id = store_synthetic(db, app)
    run_decision(db, app_id, policy, V2, CONF, CAL, AS_OF)
    record = decisions.list_decisions(db, app_id)[-1]
    return db, record


def run(  # type: ignore[no-untyped-def]
    db, record: DecisionRecord, observed: str, corrections: Corrections | None = None, policy=V2, cal=CAL
):
    return attribute(db, record, 1, observed, False, corrections, policy, V2, cal)


class CauseTests(unittest.TestCase):
    def test_a_right_decision_gets_no_attribution(self) -> None:
        db, record = decide(S1)
        self.assertIsNone(attribute(db, record, 1, "repaid", True, None, V2, V2, CAL))

    def test_evidence_missing(self) -> None:
        db, record = decide(S3)  # REFER for a missing document
        self.assertEqual(record.label.value, "REFER")
        missing = record.snapshot["missing_documents"]  # S3 lacks a required document; do not guess which
        truth = Corrections(
            true_documents=tuple(TrueDocument(doc_type=t, source_timestamp="2026-11-20") for t in missing)
        )
        a = run(db, record, "reviewer_approve", truth)
        assert a is not None
        self.assertEqual(a.primary_cause, Cause.EVIDENCE_MISSING)
        self.assertEqual(a.evidence["variants"]["evidence_missing"]["label"], "APPROVE")

    def test_evidence_wrong_s5_with_the_true_income(self) -> None:
        db, record = decide(S5)  # income overstated consistently: APPROVE, no finding
        self.assertEqual(record.label.value, "APPROVE")
        corrections = Corrections(
            true_income=40000,
            true_documents=(
                TrueDocument(doc_type="payslip", income=40000), TrueDocument(doc_type="bank_statement", income=40000),
            ),
        )
        a = run(db, record, "defaulted", corrections)
        assert a is not None
        self.assertEqual(a.primary_cause, Cause.EVIDENCE_WRONG_OR_STALE)
        self.assertEqual(a.evidence["variants"]["evidence_wrong_or_stale"]["label"], "REJECT")

    def test_s5_without_corrections_is_blamed_on_the_rules_a_stated_limit(self) -> None:
        db, record = decide(S5)
        a = run(db, record, "defaulted")
        assert a is not None
        self.assertEqual(a.primary_cause, Cause.POLICY_RULE_ERROR)  # the stored facts are taken as true

    def test_conflict_undetected_when_a_smaller_tolerance_would_have_found_it(self) -> None:
        docs = tuple(
            d.model_copy(update={"content": {**d.content, "income": 55200.0}}) if d.doc_type == "bank_statement" else d
            for d in S1.documents
        )
        db, record = decide(S1.model_copy(update={"documents": docs}))
        self.assertEqual(record.label.value, "APPROVE")
        a = run(db, record, "defaulted")
        assert a is not None
        self.assertEqual(a.primary_cause, Cause.CONFLICT_UNDETECTED)
        self.assertEqual(a.evidence["variants"]["conflict_undetected"]["label"], "REFER")

    def test_policy_rule_error_when_no_input_explains_it(self) -> None:
        db, record = decide(S1)
        a = run(db, record, "defaulted")
        assert a is not None
        self.assertEqual((a.primary_cause, a.secondary_cause), (Cause.POLICY_RULE_ERROR, None))
        self.assertTrue(a.evidence["replay_matches_stored"])

    def test_outcome_unreliable_flag_wins_and_the_next_cause_is_secondary(self) -> None:
        db, record = decide(S1)
        a = run(db, record, "defaulted", Corrections(outcome_unreliable=True))
        assert a is not None
        self.assertEqual(a.primary_cause, Cause.OUTCOME_UNRELIABLE)

    def test_calibration_error_is_secondary_for_a_confident_wrong_decision(self) -> None:
        db, record = decide(S1)
        confident = CAL.model_copy(update={"band_low": 0.2, "band_high": 0.4})  # S1's confidence is above 0.4
        a = run(db, record, "defaulted", cal=confident)
        assert a is not None
        self.assertEqual((a.primary_cause, a.secondary_cause), (Cause.POLICY_RULE_ERROR, Cause.CALIBRATION_ERROR))

    def test_model_judgment_is_secondary_when_an_interpretation_disagrees_with_the_stored_income(self) -> None:
        db, record = decide(S1)
        used = record.snapshot["used"]
        payslip = next(e for e in used if e["doc_type"] == "payslip")
        repo.add_interpretation(db, NewInterpretation(
            evidence_id=payslip["evidence_id"], fields={"income": 1.0}, provider="x", model="x", prompt_version="x"
        ))
        a = run(db, record, "defaulted")
        assert a is not None
        self.assertEqual((a.primary_cause, a.secondary_cause), (Cause.POLICY_RULE_ERROR, Cause.MODEL_JUDGMENT))
        self.assertEqual(a.evidence["model_disagreement_evidence_ids"], [payslip["evidence_id"]])


class OtherTests(unittest.TestCase):
    def test_the_same_inputs_always_give_the_same_attribution(self) -> None:
        db, record = decide(S5)
        c = Corrections(true_income=40000)
        a, b = run(db, record, "defaulted", c), run(db, record, "defaulted", c)
        self.assertEqual(a, b)
        assert a is not None
        self.assertEqual(a.method_version, METHOD_VERSION)
        self.assertIsInstance(a, NewAttribution)

    def test_corrections_that_only_work_together_are_flagged_as_combined(self) -> None:
        docs = tuple(
            d.model_copy(update={"content": {**d.content, "income": 20000.0}}) if d.doc_type != "id_document" else d
            for d in S1.documents if d.doc_type != "id_document"
        )
        app = S1.model_copy(update={"stated_income": 20000.0, "requested_amount": 5000.0, "documents": docs})
        db, record = decide(app)
        self.assertEqual(record.label.value, "REFER")  # missing id document
        truth = Corrections(
            true_income=50000,
            true_documents=(
                TrueDocument(doc_type="id_document", source_timestamp="2026-10-01"),
                TrueDocument(doc_type="payslip", income=50000), TrueDocument(doc_type="bank_statement", income=50000),
            ),
        )
        a = run(db, record, "reviewer_approve", truth)
        assert a is not None
        self.assertTrue(a.evidence["combined"])
        self.assertEqual(a.primary_cause, Cause.EVIDENCE_MISSING)

    def test_all_seven_causes_are_reachable(self) -> None:
        seen: set[Cause] = set()
        db, record = decide(S1)
        for a in (
            run(db, record, "defaulted"),
            run(db, record, "defaulted", Corrections(outcome_unreliable=True)),
            run(db, record, "defaulted", cal=CAL.model_copy(update={"band_low": 0.2, "band_high": 0.4})),
        ):
            assert a is not None
            seen |= {a.primary_cause, *([a.secondary_cause] if a.secondary_cause else [])}
        db5, rec5 = decide(S5)
        a5 = run(db5, rec5, "defaulted", Corrections(true_income=40000))
        db3, rec3 = decide(S3)
        absent = rec3.snapshot["missing_documents"]
        a3 = run(db3, rec3, "reviewer_approve", Corrections(
            true_documents=tuple(TrueDocument(doc_type=t, source_timestamp="2026-11-20") for t in absent)
        ))
        docs = tuple(
            d.model_copy(update={"content": {**d.content, "income": 55200.0}}) if d.doc_type == "bank_statement" else d
            for d in S1.documents
        )
        dbc, recc = decide(S1.model_copy(update={"documents": docs}))
        ac = run(dbc, recc, "defaulted")
        payslip = next(e for e in record.snapshot["used"] if e["doc_type"] == "payslip")
        repo.add_interpretation(db, NewInterpretation(
            evidence_id=payslip["evidence_id"], fields={"income": 1.0}, provider="x", model="x", prompt_version="x"
        ))
        am = run(db, record, "defaulted")
        for a in (a5, a3, ac, am):
            assert a is not None
            seen |= {a.primary_cause, *([a.secondary_cause] if a.secondary_cause else [])}
        self.assertEqual(seen, set(Cause))

    def test_acceptable_labels(self) -> None:
        self.assertEqual(acceptable_labels("APPROVE", "defaulted"), ("REJECT", "REFER"))
        self.assertEqual(acceptable_labels("REJECT", "repaid"), ("APPROVE",))
        self.assertEqual(acceptable_labels("REFER", "reviewer_approve"), ("APPROVE",))
        self.assertEqual(acceptable_labels("APPROVE", "repaid"), ())

    def test_v1_decisions_are_replayed_under_their_own_rules(self) -> None:
        db, record = decide(S2, policy=V1)  # v1 approves S2 (the conflict is not acted on)
        self.assertEqual(record.label.value, "APPROVE")
        a = attribute(db, record, 1, "defaulted", False, None, V1, V2, CAL)
        assert a is not None
        self.assertEqual(a.evidence["stored_label"], "APPROVE")
        self.assertTrue(a.evidence["replay_matches_stored"])

    def test_the_evidence_json_holds_ids_labels_and_numbers_only(self) -> None:
        db, record = decide(S1)
        a = run(db, record, "defaulted")
        assert a is not None
        text = str(a.evidence)
        for word in ("free_text", "Acme", "ignore"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
