import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any
from unittest import mock

from fastapi.testclient import TestClient

from backend.app.audit.anchor import read_anchor, verify_with_anchor
from backend.app.audit.chain import head, list_events, payload_hash, verify_chain
from backend.app.audit.models import AuditEvent
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.config import Settings
from backend.app.db.connection import DatabaseError, connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision import repository as decisions
from backend.app.decision.explain import PROMPT_VERSION as EXPLAIN_PROMPT
from backend.app.decision.explain import explain_decision
from backend.app.decision.models import DecisionRecord
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.extract import PROMPT_VERSION, extract_evidence
from backend.app.evidence.models import NewApplication
from backend.app.evidence.reliability import source_for
from backend.app.evidence.seed import store_synthetic
from backend.app.llm.base import LLMResult, ProviderMeta, T, TransientLLMError
from backend.app.main import create_app
from backend.app.policy.config import DEFAULT_CONFIG_PATH, V2_CONFIG_PATH, load_config
from backend.tests.test_decision_api import payload

V1, V2 = load_config(DEFAULT_CONFIG_PATH), load_config(V2_CONFIG_PATH)
CONF, CAL = load_confidence_config(), load_calibrator_config()
AS_OF = date(2026, 12, 5)
ORDER = ["evidence_assembled", "findings", "rules", "confidence", "decision"]
SECRET = "ZEBRA-UNIQUE-SECRET-MARKER"


def fresh() -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    return db


def scenario(key: str) -> g.SyntheticApplication:
    return next(a for a in g.core_scenarios() if a.key == key)


def decide(
    db: sqlite3.Connection, app: g.SyntheticApplication, rules: str = "v2", anchor: Path | None = None
) -> DecisionRecord:
    app_id = store_synthetic(db, app)
    policy = V2 if rules == "v2" else V1
    return run_decision(db, app_id, policy, V2, CONF, CAL, AS_OF, anchor)


def stages(events: list[AuditEvent]) -> list[str]:
    return [e.stage.value for e in events]


class Ok:
    name = "ok"

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        fields = {"summary": "fine"} if "summary" in schema.model_fields else {"income": 1.0}
        return LLMResult(schema.model_validate(fields), ProviderMeta("ok", "model-x", prompt_version, fell_back=True))


class Failing:
    name = "failing"

    def extract(self, task: str, prompt_version: str, text: str, schema: type[T]) -> LLMResult[T]:
        raise TransientLLMError(f"provider said {SECRET}")


class StageTests(unittest.TestCase):
    def test_a_decision_run_adds_its_five_stage_events_in_order_and_the_chain_verifies(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        events = list_events(db, decision_id=d.id)
        self.assertEqual(stages(events), ORDER)
        self.assertEqual([e.sequence for e in events], [1, 2, 3, 4, 5])
        self.assertTrue(all(e.application_id == d.application_id for e in events))
        self.assertEqual(verify_chain(db).checked, 5)
        decide(db, scenario("S2"))
        self.assertEqual(head(db)[0], 10)
        self.assertTrue(verify_chain(db).ok)

    def test_payloads_carry_the_versions_and_facts_of_each_stage(self) -> None:
        db = fresh()
        d = decide(db, scenario("S2"))
        by = {e.stage.value: e.payload for e in list_events(db, decision_id=d.id)}
        self.assertEqual(by["evidence_assembled"]["input_hash"], payload_hash(d.snapshot))
        used = [u["doc_type"] for u in by["evidence_assembled"]["used"]]
        self.assertEqual(used, ["payslip", "bank_statement", "id_document"])
        self.assertEqual({f["kind"] for f in by["findings"]["findings"]}, {"income_mismatch"})
        self.assertEqual(by["findings"]["detector_versions"], ["detect-v1"])
        self.assertEqual(by["findings"]["income_tolerance"], 0.1)
        self.assertTrue(by["findings"]["acted_on_by_rules"])
        self.assertEqual(by["rules"]["rules_version"], "rules-v2")
        self.assertEqual([r["rule_id"] for r in by["rules"]["rule_results"]], [r.rule_id for r in d.rule_results])
        self.assertTrue(all({"rule_version", "outcome"} <= set(r) for r in by["rules"]["rule_results"]))
        versions = (by["confidence"]["formula_version"], by["confidence"]["calibrator_version"])
        self.assertEqual(versions, ("evidence-conf-v1", CAL.version))
        self.assertEqual(set(by["confidence"]["components"]), {"reliability", "coverage", "freshness", "consistency"})
        self.assertEqual((by["decision"]["label"], by["decision"]["reason_code"]), ("REFER", "unresolved_conflict"))
        stored = db.execute("SELECT evidence_confidence, decision_confidence FROM confidence_record").fetchone()
        values = (by["confidence"]["evidence_confidence"], by["confidence"]["decision_confidence"])
        self.assertEqual(values, tuple(stored))

    def test_an_older_rules_version_records_findings_it_did_not_act_on(self) -> None:
        db = fresh()
        d = decide(db, scenario("S2"), rules="v1")
        by = {e.stage.value: e.payload for e in list_events(db, decision_id=d.id)}
        self.assertFalse(by["findings"]["acted_on_by_rules"])
        self.assertTrue(by["findings"]["findings"])
        self.assertEqual((by["rules"]["rules_version"], by["decision"]["label"]), ("rules-v1", "APPROVE"))

    def test_every_core_scenario_is_recorded(self) -> None:
        for key in ("S1", "S2", "S3", "S4", "S5"):
            db = fresh()
            decide(db, scenario(key))
            self.assertEqual(stages(list_events(db)), ORDER, key)
            self.assertTrue(verify_chain(db).ok, key)

    def test_a_failed_run_leaves_no_decision_no_events_and_an_unchanged_anchor(self) -> None:
        db = fresh()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        anchor = Path(tmp.name) / "head"
        decide(db, scenario("S1"), anchor=anchor)
        before = (head(db), read_anchor(anchor), db.execute("SELECT COUNT(*) FROM decision").fetchone()[0])
        with mock.patch("backend.app.decision.run.record", side_effect=sqlite3.IntegrityError("boom")):
            with self.assertRaises(DatabaseError):
                decide(db, scenario("S2"), anchor=anchor)
        after = (head(db), read_anchor(anchor), db.execute("SELECT COUNT(*) FROM decision").fetchone()[0])
        self.assertEqual(before, after)

    def test_events_never_hold_free_text_content_or_secrets(self) -> None:
        db = fresh()
        app = scenario("S4")
        docs = tuple(d.model_copy(update={"free_text": f"{d.free_text} {SECRET}"}) for d in app.documents)
        decide(db, app.model_copy(update={"documents": docs}))
        dump = json.dumps([e.payload for e in list_events(db)])
        self.assertNotIn(SECRET, dump)
        self.assertNotIn(g.PLAIN_INJECTION, dump)
        self.assertNotIn("Acme", dump)  # employer names live in document content, which is referenced by hash only

    def test_the_anchor_follows_each_committed_run(self) -> None:
        db = fresh()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        anchor = Path(tmp.name) / "head"
        decide(db, scenario("S1"), anchor=anchor)
        decide(db, scenario("S3"), anchor=anchor)
        anchored = read_anchor(anchor)
        assert anchored is not None
        self.assertEqual((anchored.sequence, anchored.head_hash), head(db))
        self.assertTrue(verify_with_anchor(db, anchor).ok)


class ModelCallTests(unittest.TestCase):
    def evidence_id(self, db: sqlite3.Connection) -> tuple[int, int]:
        app_id = repo.add_application(db, NewApplication(stated_income=60000, requested_amount=20000))
        src = repo.add_source(db, source_for("payslip", "payslip"))
        doc = scenario("S1").documents[0]
        added = repo.add_evidence(db, app_id, src, doc.doc_type, dict(doc.content), doc.source_timestamp, doc.free_text)
        eid = added[0]
        return app_id, eid

    def test_a_successful_extraction_records_metadata_in_the_same_transaction(self) -> None:
        db = fresh()
        app_id, eid = self.evidence_id(db)
        extract_evidence(db, Ok(), eid)
        (event,) = list_events(db)
        self.assertEqual(event.stage.value, "model_call")
        self.assertEqual((event.application_id, event.decision_id), (app_id, None))
        self.assertEqual(event.payload, {
            "task": "evidence-fields", "provider": "ok", "model": "model-x", "prompt_version": PROMPT_VERSION,
            "fell_back": True, "error_type": None, "evidence_id": eid,
        })
        self.assertTrue(verify_chain(db).ok)

    def test_a_failed_extraction_records_only_the_error_class(self) -> None:
        db = fresh()
        _, eid = self.evidence_id(db)
        out = extract_evidence(db, Failing(), eid)
        self.assertIsNotNone(out.error)
        (event,) = list_events(db)
        self.assertEqual(event.payload["error_type"], "TransientLLMError")
        self.assertNotIn(SECRET, json.dumps(event.payload))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM interpretation").fetchone()[0], 0)

    def test_the_interpretation_and_its_event_are_stored_together_or_not_at_all(self) -> None:
        db = fresh()
        _, eid = self.evidence_id(db)
        with mock.patch("backend.app.evidence.extract.append_event", side_effect=sqlite3.IntegrityError("boom")):
            with self.assertRaises(DatabaseError):
                extract_evidence(db, Ok(), eid)
        self.assertEqual(db.execute("SELECT COUNT(*) FROM interpretation").fetchone()[0], 0)
        self.assertEqual(list_events(db), [])

    def test_explanations_record_metadata_and_failures_record_the_error_class(self) -> None:
        db = fresh()
        d = decide(db, scenario("S1"))
        explain_decision(db, Ok(), d)
        explain_decision(db, Failing(), d)
        calls = [e for e in list_events(db, decision_id=d.id) if e.stage.value == "model_call"]
        self.assertEqual([c.payload["error_type"] for c in calls], [None, "TransientLLMError"])
        self.assertEqual(calls[0].payload["prompt_version"], EXPLAIN_PROMPT)
        self.assertEqual((calls[0].payload["provider"], calls[0].payload["model"]), ("ok", "model-x"))
        self.assertNotIn(SECRET, json.dumps([c.payload for c in calls]))
        self.assertNotIn("fine", json.dumps([c.payload for c in calls]))  # the model's summary is not recorded
        self.assertTrue(verify_chain(db).ok)
        stored = decisions.latest_decision(db, d.application_id)
        assert stored is not None
        self.assertEqual(stored.id, d.id)


class ApiTests(unittest.TestCase):
    def test_a_decision_over_http_records_events_and_writes_the_anchor_next_to_the_database(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = str(Path(tmp.name) / "t.db")
        client = TestClient(create_app(Settings(_env_file=None, database_path=path)))
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        app_id: Any = client.post("/applications", json=payload("S2")).json()["application_id"]
        client.post(f"/applications/{app_id}/verify")
        d = client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"}).json()
        self.assertEqual(d["label"], "REFER")
        db = connect(path)
        self.addCleanup(db.close)
        self.assertEqual(stages(list_events(db, decision_id=d["id"])), ORDER)
        anchor = read_anchor(Path(path + ".audit-head"))
        assert anchor is not None
        self.assertEqual((anchor.sequence, anchor.head_hash), head(db))


if __name__ == "__main__":
    unittest.main()
