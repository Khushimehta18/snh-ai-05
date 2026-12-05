import sqlite3
import unittest
from datetime import date

from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.inputs import assemble
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.models import NewApplication, Status
from backend.app.evidence.reliability import source_for
from backend.app.evidence.seed import store_synthetic
from backend.app.evidence.verify import verify_application
from backend.app.policy.config import load_config

CFG = load_config()
AS_OF = date(2026, 12, 5)


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def core(key: str) -> g.SyntheticApplication:
    return next(a for a in g.core_scenarios() if a.key == key)


class AssembleTests(unittest.TestCase):
    def test_verified_evidence_is_used_and_nothing_is_missing(self) -> None:
        db = fresh()
        app_id = store_synthetic(db, core("S1"))
        inp = assemble(db, app_id, CFG, AS_OF)
        self.assertEqual([e.doc_type for e in inp.used], ["payslip", "bank_statement", "id_document"])
        self.assertEqual((inp.excluded, inp.missing_documents), ((), ()))
        self.assertEqual((inp.stated_income, inp.requested_amount, inp.as_of), (60000, 20000, AS_OF))
        self.assertEqual(inp.used[0].content["income"], 60000)

    def test_raw_evidence_is_excluded_and_counts_as_missing(self) -> None:
        db = fresh()
        app_id = store_synthetic(db, core("S1"), verify=False)
        inp = assemble(db, app_id, CFG, AS_OF)
        self.assertEqual(inp.used, ())
        self.assertEqual({e.status for e in inp.excluded}, {Status.RAW})
        self.assertEqual(inp.missing_documents, CFG.required_documents)

    def test_rejected_evidence_is_excluded_with_its_status(self) -> None:
        db = fresh()
        app_id = repo.add_application(db, NewApplication(stated_income=60000, requested_amount=20000))
        src = repo.add_source(db, source_for("p", "payslip"))
        bad, _ = repo.add_evidence(db, app_id, src, "payslip", {"income": -5}, "2026-11-20", "x")
        verify_application(db, app_id)
        inp = assemble(db, app_id, CFG, AS_OF)
        self.assertEqual([(e.evidence_id, e.status) for e in inp.excluded], [(bad, Status.REJECTED)])
        self.assertIn("payslip", inp.missing_documents)

    def test_missing_list_follows_the_checklist_order(self) -> None:
        db = fresh()
        inp = assemble(db, store_synthetic(db, core("S3")), CFG, AS_OF)
        self.assertEqual(inp.missing_documents, ("bank_statement",))

    def test_free_text_and_interpretations_are_not_in_the_input(self) -> None:
        db = fresh()
        inp = assemble(db, store_synthetic(db, core("S4")), CFG, AS_OF)
        dumped = inp.model_dump_json() + str(inp.snapshot())
        self.assertNotIn(g.PLAIN_INJECTION, dumped)
        self.assertNotIn("Payslip.", dumped)
        fields = {
            "application_id", "stated_income", "requested_amount", "as_of", "used", "excluded", "missing_documents",
            "findings",  # structured findings from the deterministic detectors, never text
        }
        self.assertEqual(set(inp.model_fields), fields)

    def test_snapshot_names_the_evidence_and_the_date(self) -> None:
        db = fresh()
        snap = assemble(db, store_synthetic(db, core("S3")), CFG, AS_OF).snapshot()
        self.assertEqual(snap["as_of"], "2026-12-05")
        self.assertEqual(snap["missing_documents"], ["bank_statement"])
        self.assertEqual(len(snap["used"][0]["content_hash"]), 64)
        self.assertEqual(snap["excluded"], [])

    def test_unknown_application(self) -> None:
        with self.assertRaises(LookupError):
            assemble(fresh(), 7, CFG, AS_OF)

    def test_rule_input_carries_only_numbers_and_missing_types(self) -> None:
        db = fresh()
        ri = assemble(db, store_synthetic(db, core("S3")), CFG, AS_OF).rule_input()
        self.assertEqual((ri.stated_income, ri.requested_amount), (60000, 20000))
        self.assertEqual(ri.missing_documents, ("bank_statement",))

    def test_missing_list_equals_the_planted_labels_on_the_synthetic_set(self) -> None:
        db = fresh()
        checked = planted = 0
        for app in g.generate(g.FIXTURE_SEED, 120):
            inp = assemble(db, store_synthetic(db, app), CFG, AS_OF)
            self.assertEqual(set(inp.missing_documents), set(app.labels.missing), app.key)
            self.assertEqual(inp.excluded, (), app.key)
            checked += 1
            planted += bool(app.labels.missing)
        self.assertGreater(planted, 5)
        self.assertEqual(checked, 125)


if __name__ == "__main__":
    unittest.main()
