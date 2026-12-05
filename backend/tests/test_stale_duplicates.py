import sqlite3
import unittest
from datetime import date, timedelta

from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.inputs import DecisionInput, UsedEvidence, assemble
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.seed import store_synthetic
from backend.app.findings.detect import detect_all, duplicate_documents, stale_documents
from backend.app.findings.models import FindingKind, Severity
from backend.app.findings.repository import add_findings, list_findings
from backend.app.policy.config import load_config

CFG = load_config()
AS_OF = date(2026, 12, 5)
LIMIT = 90


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def ev(i: int, doc_type: str, content: dict[str, object], when: date) -> UsedEvidence:
    return UsedEvidence(
        evidence_id=i, doc_type=doc_type, content_hash=f"h{i}", content=content, source_timestamp=when.isoformat(),
        reliability=0.8,
    )


def inp(used: list[UsedEvidence], as_of: date = AS_OF) -> DecisionInput:
    return DecisionInput(
        application_id=1, stated_income=60000, requested_amount=1000, as_of=as_of, used=tuple(used), excluded=(),
        missing_documents=(),
    )


class StaleTests(unittest.TestCase):
    def test_age_boundary(self) -> None:
        for days, expected in ((0, 0), (89, 0), (90, 0), (91, 1), (200, 1)):
            doc = ev(1, "payslip", {}, AS_OF - timedelta(days=days))
            self.assertEqual(len(stale_documents(inp([doc]), LIMIT)), expected, days)

    def test_the_limit_comes_from_the_argument(self) -> None:
        doc = ev(1, "payslip", {}, AS_OF - timedelta(days=40))
        self.assertEqual(stale_documents(inp([doc]), 30)[0].details["age_days"], 40)
        self.assertEqual(stale_documents(inp([doc]), 60), [])

    def test_the_finding_names_the_document_and_is_low_severity(self) -> None:
        f = stale_documents(inp([ev(7, "bank_statement", {}, AS_OF - timedelta(days=120))]), LIMIT)[0]
        self.assertEqual((f.kind, f.severity, f.evidence_ids), (FindingKind.STALE, Severity.LOW, (7,)))
        self.assertEqual((f.details["document"], f.details["max_age_days"]), ("bank_statement", LIMIT))

    def test_a_future_dated_document_is_not_stale(self) -> None:
        self.assertEqual(stale_documents(inp([ev(1, "payslip", {}, AS_OF + timedelta(days=3))]), LIMIT), [])

    def test_the_same_documents_age_with_the_as_of_date(self) -> None:
        doc = ev(1, "payslip", {}, date(2026, 11, 20))
        self.assertEqual(stale_documents(inp([doc]), LIMIT), [])
        later = inp([doc], as_of=date(2027, 3, 1))
        self.assertEqual(len(stale_documents(later, LIMIT)), 1)


class DuplicateTests(unittest.TestCase):
    def test_same_type_and_same_content_is_a_duplicate(self) -> None:
        a, b = ev(1, "payslip", {"income": 5000}, AS_OF), ev(2, "payslip", {"income": 5000}, AS_OF)
        found = duplicate_documents(inp([a, b]))
        self.assertEqual([(f.kind, f.severity, f.evidence_ids) for f in found],
                         [(FindingKind.DUPLICATE, Severity.LOW, (1, 2))])

    def test_different_content_type_or_empty_content_is_not(self) -> None:
        cases = [
            [ev(1, "payslip", {"income": 5000}, AS_OF), ev(2, "payslip", {"income": 5001}, AS_OF)],
            [ev(1, "payslip", {"income": 5000}, AS_OF), ev(2, "bank_statement", {"income": 5000}, AS_OF)],
            [ev(1, "id_document", {}, AS_OF), ev(2, "id_document", {}, AS_OF)],
        ]
        for used in cases:
            self.assertEqual(duplicate_documents(inp(used)), [])

    def test_a_triple_gives_every_pair(self) -> None:
        docs = [ev(i, "payslip", {"income": 5000}, AS_OF) for i in (1, 2, 3)]
        self.assertEqual(sorted(f.evidence_ids for f in duplicate_documents(inp(docs))), [(1, 2), (1, 3), (2, 3)])


class StoreAndScenarioTests(unittest.TestCase):
    def test_duplicate_finding_becomes_a_duplicates_edge_and_reruns_add_nothing(self) -> None:
        db = fresh()
        app = next(a for a in g.core_scenarios() if a.key == "S1")
        payslip = next(d for d in app.documents if d.doc_type == "payslip")
        twin = payslip.model_copy(update={"free_text": payslip.free_text + " Reissued copy."})
        two = app.model_copy(update={"documents": (*app.documents, twin)})
        data = assemble(db, store_synthetic(db, two), CFG, AS_OF)
        self.assertEqual(len(data.used), 4)  # a differently worded copy is separate evidence
        found = detect_all(data, 0.10, LIMIT)
        add_findings(db, found)
        add_findings(db, found)
        kinds = [f.kind for f in list_findings(db, data.application_id)]
        self.assertEqual(kinds, [FindingKind.DUPLICATE])
        self.assertEqual([e.relation.value for e in repo.list_edges(db, data.application_id)], ["duplicates"])

    def test_core_scenarios_have_no_stale_or_duplicate_findings(self) -> None:
        db = fresh()
        for app in g.core_scenarios():
            data = assemble(db, store_synthetic(db, app), CFG, AS_OF)
            self.assertEqual(stale_documents(data, LIMIT) + duplicate_documents(data), [], app.key)

    def test_detection_is_deterministic(self) -> None:
        db = fresh()
        data = assemble(db, store_synthetic(db, g.core_scenarios()[1]), CFG, AS_OF)
        self.assertEqual(detect_all(data, 0.10, LIMIT), detect_all(data, 0.10, LIMIT))


class FixtureTests(unittest.TestCase):
    def test_stale_findings_match_the_planted_labels_on_the_synthetic_set(self) -> None:
        db = fresh()
        planted = 0
        for app in g.generate(g.FIXTURE_SEED, 300):
            data = assemble(db, store_synthetic(db, app), CFG, AS_OF)
            by_id = {e.evidence_id: e.doc_type for e in data.used}
            got = {by_id[f.evidence_ids[0]] for f in stale_documents(data, LIMIT)}
            self.assertEqual(got, set(app.labels.stale), app.key)
            self.assertEqual(duplicate_documents(data), [], app.key)  # the generator plants no duplicates
            planted += len(app.labels.stale)
        self.assertGreater(planted, 30)


if __name__ == "__main__":
    unittest.main()
