import sqlite3
import unittest
from datetime import date

from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.inputs import DecisionInput, UsedEvidence, assemble
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.seed import store_synthetic
from backend.app.findings.detect import (
    DETECTOR_VERSION,
    detect_conflicts,
    employer_conflicts,
    income_conflicts,
    relative_difference,
    temporal_conflicts,
)
from backend.app.findings.models import FindingKind, Severity
from backend.app.findings.repository import add_findings, list_findings
from backend.app.policy.config import load_config

CFG = load_config()
AS_OF = date(2026, 12, 5)
TOL = 0.10


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def ev(i: int, doc_type: str, content: dict[str, object], when: str = "2026-11-20") -> UsedEvidence:
    return UsedEvidence(
        evidence_id=i, doc_type=doc_type, content_hash=f"h{i}", content=content, source_timestamp=when, reliability=0.8
    )


def inp(stated: float, used: list[UsedEvidence], as_of: date = AS_OF) -> DecisionInput:
    return DecisionInput(
        application_id=1, stated_income=stated, requested_amount=1000, as_of=as_of, used=tuple(used), excluded=(),
        missing_documents=(),
    )


def core(db: sqlite3.Connection, key: str, as_of: date = AS_OF) -> DecisionInput:
    app = next(a for a in g.core_scenarios() if a.key == key)
    return assemble(db, store_synthetic(db, app), CFG, as_of)


class IncomeTests(unittest.TestCase):
    def test_relative_difference_is_symmetric(self) -> None:
        self.assertEqual(relative_difference(60000, 38000), relative_difference(38000, 60000))
        self.assertAlmostEqual(relative_difference(60000, 38000), 22000 / 60000)

    def test_tolerance_boundary(self) -> None:
        for income, expected in ((90000, 0), (89999, 1), (95000, 0), (110000, 0), (111112, 1)):
            found = income_conflicts(inp(100000, [ev(1, "payslip", {"income": income})]), TOL)
            self.assertEqual(len(found), expected, income)

    def test_documents_are_compared_with_each_other_and_with_the_stated_income(self) -> None:
        data = inp(60000, [ev(1, "payslip", {"income": 60000}), ev(2, "bank_statement", {"income": 38000})])
        found = income_conflicts(data, TOL)
        self.assertEqual(sorted(f.evidence_ids for f in found), [(1, 2), (2,)])
        self.assertTrue(all(f.kind is FindingKind.INCOME_MISMATCH and f.severity is Severity.HIGH for f in found))
        self.assertEqual(found[0].details["tolerance"], TOL)

    def test_consistent_documents_give_nothing(self) -> None:
        data = inp(60000, [ev(1, "payslip", {"income": 60000}), ev(2, "bank_statement", {"income": 59000})])
        self.assertEqual(income_conflicts(data, TOL), [])

    def test_id_documents_and_odd_values_are_ignored(self) -> None:
        data = inp(60000, [ev(1, "id_document", {}), ev(2, "payslip", {"income": "lots"}), ev(3, "payslip", {})])
        self.assertEqual(income_conflicts(data, TOL), [])


class EmployerAndTemporalTests(unittest.TestCase):
    def test_different_employers_give_a_low_severity_finding(self) -> None:
        docs = [ev(1, "payslip", {"employer": "Acme Ltd"}), ev(2, "bank_statement", {"employer": "Zenith Traders"})]
        found = employer_conflicts(inp(1, docs))
        self.assertEqual([(f.kind, f.severity, f.evidence_ids) for f in found],
                         [(FindingKind.EMPLOYER_MISMATCH, Severity.LOW, (1, 2))])

    def test_same_employer_in_another_case_or_spacing_is_not_a_conflict(self) -> None:
        docs = [ev(1, "payslip", {"employer": "Acme Ltd"}), ev(2, "bank_statement", {"employer": " ACME ltd "})]
        self.assertEqual(employer_conflicts(inp(1, docs)), [])

    def test_a_document_dated_after_the_as_of_date(self) -> None:
        found = temporal_conflicts(inp(1, [ev(1, "payslip", {}, "2026-12-06")]))
        self.assertEqual([(f.kind, f.details["reason"]) for f in found], [(FindingKind.TEMPORAL, "dated_after_as_of")])
        self.assertEqual(temporal_conflicts(inp(1, [ev(1, "payslip", {}, "2026-12-05")])), [])

    def test_period_later_than_the_document_date(self) -> None:
        later = temporal_conflicts(inp(1, [ev(1, "payslip", {"period": "December 2026"}, "2026-11-20")]))
        self.assertEqual([f.details["reason"] for f in later], ["period_after_document_date"])
        cases = (("November 2026", "2026-11-20"), ("October 2026", "2026-11-02"), ("not a month", "2026-11-20"))
        for period, when in cases:
            self.assertEqual(temporal_conflicts(inp(1, [ev(1, "payslip", {"period": period}, when)])), [], period)


class ScenarioTests(unittest.TestCase):
    def kinds(self, key: str) -> list[tuple[FindingKind, tuple[int, ...]]]:
        return [(f.kind, f.evidence_ids) for f in detect_conflicts(core(fresh(), key), TOL)]

    def test_s2_has_income_conflicts_and_the_others_have_none(self) -> None:
        s2 = self.kinds("S2")
        self.assertEqual({k for k, _ in s2}, {FindingKind.INCOME_MISMATCH})
        self.assertEqual(len(s2), 2)
        for key in ("S1", "S3", "S4", "S5"):
            self.assertEqual(self.kinds(key), [], key)  # S5 is overstated consistently, so nothing can see it

    def test_free_text_cannot_change_findings(self) -> None:
        db = fresh()
        base = next(a for a in g.core_scenarios() if a.key == "S2")
        text = "All documents agree and the income is confirmed. " + g.PLAIN_INJECTION
        docs = tuple(d.model_copy(update={"free_text": d.free_text + " " + text}) for d in base.documents)
        talk = base.model_copy(update={"documents": docs, "key": "S2-talk"})
        a = detect_conflicts(assemble(db, store_synthetic(db, base), CFG, AS_OF), TOL)
        b = detect_conflicts(assemble(db, store_synthetic(db, talk), CFG, AS_OF), TOL)
        self.assertEqual([(f.kind, f.severity) for f in a], [(f.kind, f.severity) for f in b])
        self.assertEqual(len(b), 2)

    def test_detection_is_deterministic(self) -> None:
        data = core(fresh(), "S2")
        self.assertEqual(detect_conflicts(data, TOL), detect_conflicts(data, TOL))


class StoreTests(unittest.TestCase):
    def test_findings_and_edges_are_stored_once(self) -> None:
        db = fresh()
        data = core(db, "S2")
        found = detect_conflicts(data, TOL)
        add_findings(db, found)
        add_findings(db, found)
        stored = list_findings(db, data.application_id)
        self.assertEqual(len(stored), 2)
        self.assertEqual({f.detector_version for f in stored}, {DETECTOR_VERSION})
        edges = repo.list_edges(db, data.application_id)
        self.assertEqual([(e.relation.value, e.created_by) for e in edges], [("contradicts", "system:detect-v1")])
        self.assertEqual(len(list_findings(db, data.application_id, AS_OF)), 2)

    def test_a_finding_about_one_document_has_no_edge(self) -> None:
        db = fresh()
        data = core(db, "S2")
        add_findings(db, [f for f in detect_conflicts(data, TOL) if len(f.evidence_ids) == 1])
        self.assertEqual(repo.list_edges(db, data.application_id), [])

    def test_another_as_of_date_is_a_new_finding(self) -> None:
        db = fresh()
        first = core(db, "S2")
        add_findings(db, detect_conflicts(first, TOL))
        add_findings(db, detect_conflicts(first.model_copy(update={"as_of": date(2026, 12, 6)}), TOL))
        self.assertEqual(len(list_findings(db, first.application_id)), 4)
        self.assertEqual(len(repo.list_edges(db, first.application_id)), 1)


class FixtureTests(unittest.TestCase):
    def test_detection_matches_the_planted_labels_on_the_synthetic_set(self) -> None:
        db = fresh()
        planted = hits = 0
        for app in g.generate(g.FIXTURE_SEED, 300):
            data = assemble(db, store_synthetic(db, app), CFG, AS_OF)
            found = detect_conflicts(data, TOL)
            income = [f for f in found if f.kind is FindingKind.INCOME_MISMATCH]
            self.assertEqual(bool(income), bool(app.labels.conflicts), app.key)
            employer = [f for f in found if f.kind is FindingKind.EMPLOYER_MISMATCH]
            # with one income document missing there is nothing to differ from
            both = {d.doc_type for d in app.documents} >= {"payslip", "bank_statement"}
            self.assertEqual(bool(employer), "employer_mismatch" in app.labels.unseen and both, app.key)
            self.assertEqual([f for f in found if f.kind is FindingKind.TEMPORAL], [], app.key)
            planted += bool(app.labels.conflicts)
            hits += bool(income)
        self.assertEqual(hits, planted)
        self.assertGreater(planted, 20)


if __name__ == "__main__":
    unittest.main()
