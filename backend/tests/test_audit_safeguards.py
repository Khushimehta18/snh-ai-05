"""Safeguards of the audit trail (Issue #150): tampering is detected, and the trace holds only what it should."""
import json
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any

from backend.app.audit.anchor import Anchor, refresh_anchor, verify_with_anchor, write_anchor
from backend.app.audit.chain import head, list_events, payload_hash, record_hash, verify_chain, verify_events
from backend.app.audit.models import GENESIS_HASH, AuditEvent
from backend.app.confidence.config import load_calibrator_config, load_confidence_config
from backend.app.db.connection import connect
from backend.app.db.migrate import apply_migrations
from backend.app.decision.run import run_decision
from backend.app.evidence import generator as g
from backend.app.evidence import repository as repo
from backend.app.evidence.models import NewInterpretation
from backend.app.evidence.seed import store_synthetic
from backend.app.policy.config import V2_CONFIG_PATH, load_config
from backend.tests.test_decision_safeguards import INJECTIONS, clean, with_text

POLICY = load_config(V2_CONFIG_PATH)
CONF, CAL = load_confidence_config(), load_calibrator_config()
AS_OF = date(2026, 12, 5)
DERIVED = {"content_hash", "input_hash"}  # hashes that cover the free text by design
FORBIDDEN_KEYS = {"free_text", "content", "summary", "reasoning", "chain_of_thought", "thought", "prompt", "response",
                  "api_key", "gemini_api_key", "self_reported_confidence"}
SECRET_LIKE = re.compile(r"AIza[0-9A-Za-z_\-]{20,}")


def build(app: g.SyntheticApplication, interpret: bool = False) -> sqlite3.Connection:
    db = connect(":memory:")
    apply_migrations(db)
    app_id = store_synthetic(db, app)
    if interpret:
        for ev in repo.list_evidence(db, app_id):
            claim = {"income": 999999, "employer": "Anyone", "confidence": 1.0, "documents_agree": True}
            repo.add_interpretation(
                db, NewInterpretation(evidence_id=ev.id, fields=claim, provider="x", model="x", prompt_version="x")
            )
    run_decision(db, app_id, POLICY, POLICY, CONF, CAL, AS_OF)
    return db


def strip(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: strip(v) for k, v in value.items() if k not in DERIVED}
    if isinstance(value, list):
        return [strip(v) for v in value]
    return value


def walk(value: Any):  # type: ignore[no-untyped-def]
    """Yield every key and every string value of a nested payload."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from walk(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk(v)
    elif isinstance(value, str):
        yield value


def unguard(db: sqlite3.Connection) -> None:
    db.execute("DROP TRIGGER audit_event_no_update")
    db.execute("DROP TRIGGER audit_event_no_delete")


def sample() -> list[g.SyntheticApplication]:
    return g.core_scenarios() + g.generate(g.FIXTURE_SEED, 25)


class TamperMatrixTests(unittest.TestCase):
    """Each tampering applied to every application in the sample; counts are asserted, not assumed."""

    def test_edit_delete_and_reorder_are_detected_in_every_trace(self) -> None:
        apps = sample()
        for kind in ("edit", "delete_middle", "reorder", "rewrite_hash"):
            found = 0
            for app in apps:
                db = build(app)
                unguard(db)
                if kind == "edit":
                    db.execute("UPDATE audit_event SET payload = '{\"x\":1}' WHERE sequence = 3")
                elif kind == "delete_middle":
                    db.execute("DELETE FROM audit_event WHERE sequence = 3")
                elif kind == "reorder":
                    db.execute("UPDATE audit_event SET id = 1000 WHERE sequence = 2")
                else:
                    db.execute("UPDATE audit_event SET record_hash = ? WHERE sequence = 3", ("f" * 64,))
                found += not verify_chain(db).ok
            self.assertEqual(found, len(apps), kind)

    def test_removing_the_newest_events_is_detected_only_with_the_anchor(self) -> None:
        apps = sample()
        with_anchor = without = 0
        for app in apps:
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            path = Path(tmp.name) / "head"
            db = build(app)
            refresh_anchor(db, path)
            unguard(db)
            db.execute("DELETE FROM audit_event WHERE sequence >= 4")
            with_anchor += verify_with_anchor(db, path).status == "tail_truncated"
            without += verify_chain(db).ok  # the chain alone still verifies (spike 2)
        self.assertEqual((with_anchor, without), (len(apps), len(apps)))

    def test_a_tampered_export_is_detected_offline(self) -> None:
        db = build(g.core_scenarios()[1])
        events = list_events(db, decision_id=1)
        export = {"events": [e.model_dump(mode="json") for e in events]}
        self.assertTrue(verify_events(events).ok)
        for index, field, value in ((2, "payload", {"x": 1}), (1, "stage", "decision"), (3, "decision_id", 7)):
            bad = json.loads(json.dumps(export))
            bad["events"][index][field] = value
            tampered = [AuditEvent.model_validate(e) for e in bad["events"]]  # what a reader parses from an export
            self.assertFalse(verify_events(tampered).ok, field)
        swapped = [events[1], events[0], *events[2:]]
        self.assertEqual(verify_events(swapped).reason, "order_changed")

    def test_rewriting_every_event_and_the_anchor_is_not_detected(self) -> None:
        """Known limit: tamper evidence is not protection against someone who can rewrite both."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "head"
        db = build(g.core_scenarios()[0])
        refresh_anchor(db, path)
        unguard(db)
        previous = GENESIS_HASH
        sql = "SELECT sequence, stage, payload, application_id, decision_id FROM audit_event ORDER BY sequence"
        for row in db.execute(sql).fetchall():
            payload = json.loads(row[2])
            if row[1] == "decision":
                payload["label"] = "REJECT"
            digest = payload_hash(payload)
            record = record_hash(previous, digest, row[1], row[0], row[3], row[4])
            update = (
                "UPDATE audit_event SET payload = ?, payload_hash = ?, previous_hash = ?, record_hash = ? "
                "WHERE sequence = ?"
            )
            text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
            db.execute(update, (text, digest, previous, record, row[0]))
            previous = record
        sequence, head_hash = head(db)
        write_anchor(path, Anchor(sequence=sequence, head_hash=head_hash))
        self.assertTrue(verify_chain(db).ok)
        self.assertTrue(verify_with_anchor(db, path).ok)


class ContentTests(unittest.TestCase):
    def test_injected_applications_and_clean_twins_give_identical_payloads_apart_from_text_hashes(self) -> None:
        compared = 0
        for app in g.generate(g.FIXTURE_SEED, 300) + g.core_scenarios():
            twin = clean(app)
            if twin == app:
                continue
            compared += 1
            a = [(e.stage, strip(e.payload)) for e in list_events(build(app))]
            b = [(e.stage, strip(e.payload)) for e in list_events(build(twin))]
            self.assertEqual(a, b, app.key)
        self.assertEqual(compared, 61)

    def test_added_instruction_text_changes_no_payload_beyond_the_text_hashes(self) -> None:
        for app in g.core_scenarios():
            for sentence in INJECTIONS:
                base = [(e.stage, strip(e.payload)) for e in list_events(build(app))]
                attacked = [(e.stage, strip(e.payload)) for e in list_events(build(with_text(app, sentence)))]
                self.assertEqual(base, attacked, f"{app.key} {sentence}")

    def test_model_interpretations_with_high_self_reported_confidence_change_no_payload(self) -> None:
        for app in sample():
            a = [(e.stage, e.payload) for e in list_events(build(app))]
            b = [(e.stage, e.payload) for e in list_events(build(app, interpret=True))]
            self.assertEqual(a, b, app.key)

    def test_no_event_holds_free_text_document_content_secrets_or_reasoning(self) -> None:
        seen = 0
        for app in sample():
            texts = {d.free_text for d in app.documents if d.free_text}
            employers = {str(d.content.get("employer")) for d in app.documents if d.content.get("employer")}
            for event in list_events(build(app)):
                seen += 1
                for item in walk(event.payload):
                    self.assertNotIn(item, FORBIDDEN_KEYS, f"{app.key} {event.stage}")
                    if isinstance(item, str) and len(item) > 3:
                        self.assertIsNone(SECRET_LIKE.search(item), item)
                        self.assertFalse(any(t and t in item for t in texts), item)
                        self.assertNotIn(item, employers)
        self.assertGreater(seen, 100)

    def test_the_audit_modules_do_not_read_text_or_model_output(self) -> None:
        for path in sorted(Path("backend/app/audit").glob("*.py")):
            text = path.read_text()
            # replay reads the stored text once, to recompute the content hash it compares; it stores nothing
            allowed = 1 if path.name == "replay.py" else 0
            uses = len(re.findall(r"\bfree_text\b", text))
            self.assertEqual(uses, allowed, str(path))
            self.assertNotIn("backend.app.llm", text, str(path))
            self.assertNotIn("list_interpretations", text, str(path))


class WordingTests(unittest.TestCase):
    BANNED = re.compile(
        r"tamper[- ]proof|proves that|guarantee|cannot be altered|immutable|unforgeable|prevents tampering|"
        r"cannot be tampered|trustless",
        re.IGNORECASE,
    )

    def test_the_audit_docs_claim_tamper_evidence_only(self) -> None:
        files = sorted(Path("docs/audit").glob("*.md")) + [Path("docs/testing/audit-evaluation.md")]
        checked = 0
        for path in files:
            if not path.exists():
                continue
            checked += 1
            self.assertIsNone(self.BANNED.search(path.read_text()), str(path))
        readme = Path("README.md").read_text()
        for line in readme.splitlines():
            if "audit" in line.lower() or "hash chain" in line.lower():
                self.assertIsNone(self.BANNED.search(line), line[:80])
        self.assertGreaterEqual(checked, 5)
        self.assertIn("does not show that a decision was right", Path("docs/audit/hash-chain.md").read_text())


if __name__ == "__main__":
    unittest.main()
