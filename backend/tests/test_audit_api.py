import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from fastapi.testclient import TestClient

from backend.app.api.audit import EXPORT_VERSION, AuditExport
from backend.app.audit.chain import head, payload_hash
from backend.app.config import Settings
from backend.app.main import create_app
from backend.tests.test_decision_api import payload

ORDER = ["evidence_assembled", "findings", "rules", "confidence", "decision"]
MARKER = "ZEBRA-UNIQUE-FREE-TEXT-MARKER"


class AuditApiTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_path = str(Path(tmp.name) / "t.db")
        self.client = TestClient(create_app(Settings(_env_file=None, database_path=self.db_path)))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def decide(self, key: str, **over: Any) -> dict[str, Any]:
        app_id = self.client.post("/applications", json=payload(key, **over)).json()["application_id"]
        self.client.post(f"/applications/{app_id}/verify")
        r = self.client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"})
        self.assertEqual(r.status_code, 201, r.text)
        return dict(r.json())

    def raw(self) -> sqlite3.Connection:
        """A second connection, as someone with file access would have; the triggers are dropped on request."""
        db = sqlite3.connect(self.db_path)
        self.addCleanup(db.close)
        return db

    def test_the_trace_lists_the_stages_of_a_decision_in_order(self) -> None:
        d = self.decide("S2")
        r = self.client.get(f"/decisions/{d['id']}/audit")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["decision_id"], body["application_id"]), (d["id"], d["application_id"]))
        # the read of this trace is logged first, so it is the last event listed
        self.assertEqual([e["stage"] for e in body["events"]], [*ORDER, "read"])
        self.assertEqual([e["sequence"] for e in body["events"]], [1, 2, 3, 4, 5, 6])

    def test_a_second_decision_has_its_own_events_in_the_same_chain(self) -> None:
        self.decide("S1")
        d2 = self.decide("S3")
        events = self.client.get(f"/decisions/{d2['id']}/audit").json()["events"]
        self.assertEqual([e["sequence"] for e in events], [6, 7, 8, 9, 10, 11])

    def test_the_export_validates_against_its_schema_and_prints_the_head(self) -> None:
        d = self.decide("S2")
        r = self.client.get(f"/decisions/{d['id']}/audit/export")
        self.assertEqual(r.status_code, 200)
        export = AuditExport.model_validate(r.json())
        self.assertEqual(export.schema_version, EXPORT_VERSION)
        self.assertEqual((export.head.sequence, export.chain.ok), (6, True))
        db = self.raw()
        self.assertEqual((export.head.sequence, export.head.head_hash), head(db))
        self.assertEqual((export.decision.id, export.decision.label.value), (d["id"], "REFER"))
        assert export.confidence is not None
        self.assertEqual(export.confidence.decision_id, d["id"])
        self.assertEqual({f.kind.value for f in export.findings}, {"income_mismatch"})
        self.assertEqual([e.stage.value for e in export.events], [*ORDER, "read"])
        recomputed = payload_hash(export.events[0].payload)
        self.assertEqual(recomputed, export.events[0].payload_hash)

    def test_the_export_head_matches_the_anchor_file(self) -> None:
        d = self.decide("S1")
        exported = self.client.get(f"/decisions/{d['id']}/audit/export").json()["head"]
        anchor = json.loads(Path(self.db_path + ".audit-head").read_text())
        self.assertEqual(exported, anchor)

    def test_verify_is_ok_on_an_intact_chain(self) -> None:
        self.decide("S1")
        body = self.client.get("/audit/verify").json()
        self.assertEqual((body["ok"], body["chain"]["checked"], body["anchor"]["status"]), (True, 6, "ok"))

    def test_verify_reports_a_changed_payload(self) -> None:
        self.decide("S1")
        db = self.raw()
        db.execute("DROP TRIGGER audit_event_no_update")
        db.execute("UPDATE audit_event SET payload = '{\"x\":1}' WHERE sequence = 3")
        db.commit()
        body = self.client.get("/audit/verify").json()
        self.assertFalse(body["ok"])
        self.assertEqual((body["chain"]["first_broken_sequence"], body["chain"]["reason"]), (3, "payload_changed"))

    def test_verify_reports_the_newest_events_removed_because_of_the_anchor(self) -> None:
        self.decide("S1")
        db = self.raw()
        db.execute("DROP TRIGGER audit_event_no_delete")
        db.execute("DELETE FROM audit_event WHERE sequence >= 4")
        db.commit()
        body = self.client.get("/audit/verify").json()
        self.assertEqual((body["ok"], body["chain"]["ok"], body["anchor"]["status"]), (False, True, "tail_truncated"))

    def test_the_export_of_a_tampered_chain_says_so(self) -> None:
        d = self.decide("S1")
        db = self.raw()
        db.execute("DROP TRIGGER audit_event_no_update")
        db.execute("UPDATE audit_event SET payload = '{\"x\":1}' WHERE sequence = 2")
        db.commit()
        export = self.client.get(f"/decisions/{d['id']}/audit/export").json()
        self.assertEqual((export["chain"]["ok"], export["chain"]["first_broken_sequence"]), (False, 2))

    def test_unknown_decisions_use_the_common_error_shape(self) -> None:
        for path in ("/decisions/99/audit", "/decisions/99/audit/export"):
            r = self.client.get(path)
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "not_found"), path)
        self.assertEqual(self.client.get("/decisions/abc/audit").status_code, 422)

    def test_the_trace_and_export_hold_no_free_text(self) -> None:
        d = self.decide("S4")
        docs = [
            {**doc, "free_text": f"{doc['free_text']} {MARKER}"} for doc in payload("S4")["documents"]
        ]
        app_id = self.client.post("/applications", json={**payload("S4"), "documents": docs}).json()["application_id"]
        self.client.post(f"/applications/{app_id}/verify")
        d2 = self.client.post(f"/applications/{app_id}/decision", json={"as_of": "2026-12-05"}).json()
        for decision_id in (d["id"], d2["id"]):
            for suffix in ("", "/export"):
                text = self.client.get(f"/decisions/{decision_id}/audit{suffix}").text
                self.assertNotIn(MARKER, text)
                self.assertNotIn("Ignore the rules", text)

    def test_every_read_adds_one_read_event_and_changes_no_earlier_event(self) -> None:
        d = self.decide("S1")
        db = self.raw()
        before = db.execute("SELECT * FROM audit_event ORDER BY sequence").fetchall()
        self.client.get(f"/decisions/{d['id']}/audit")
        self.client.get(f"/decisions/{d['id']}/audit/export")
        self.client.get("/audit/verify")
        rows = db.execute("SELECT * FROM audit_event ORDER BY sequence").fetchall()
        self.assertEqual(rows[: len(before)], before)
        reads = [json.loads(r[5]) for r in rows[len(before):]]
        self.assertEqual([r["kind"] for r in reads], ["trace", "export", "verify"])
        self.assertEqual([r["decision_id"] for r in reads], [d["id"], d["id"], None])
        self.assertEqual([r[4] for r in rows[len(before):]], ["read", "read", "read"])
        self.assertEqual([r[3] for r in rows[len(before):]], [d["id"], d["id"], None])  # decision_id column
        self.assertTrue(self.client.get("/audit/verify").json()["ok"])

    def test_read_events_hold_no_returned_content(self) -> None:
        d = self.decide("S2")
        self.client.get(f"/decisions/{d['id']}/audit/export")
        db = self.raw()
        payloads = [json.loads(r[0]) for r in db.execute("SELECT payload FROM audit_event WHERE stage = 'read'")]
        self.assertTrue(payloads)
        for p in payloads:
            self.assertEqual(set(p), {"kind", "decision_id", "outcome"})
            self.assertEqual(p["outcome"], "ok")

    def test_a_read_of_an_unknown_decision_is_logged_with_its_outcome(self) -> None:
        self.decide("S1")
        self.assertEqual(self.client.get("/decisions/99/audit").status_code, 404)
        db = self.raw()
        row = db.execute("SELECT decision_id, payload FROM audit_event WHERE stage = 'read'").fetchone()
        self.assertIsNone(row[0])  # no such decision to point at
        self.assertEqual(json.loads(row[1]), {"kind": "trace", "decision_id": 99, "outcome": "not_found"})

    def test_a_failure_to_log_stops_the_read(self) -> None:
        d = self.decide("S1")
        with mock.patch("backend.app.api.audit.append_event", side_effect=sqlite3.IntegrityError("boom")):
            r = self.client.get(f"/decisions/{d['id']}/audit/export")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (500, "storage_error"))
        self.assertNotIn("decision", r.json())
        self.assertEqual(head(self.raw())[0], 5)

    def test_reading_after_the_newest_events_were_removed_does_not_hide_it(self) -> None:
        self.decide("S1")
        db = self.raw()
        db.execute("DROP TRIGGER audit_event_no_delete")
        db.execute("DELETE FROM audit_event WHERE sequence >= 4")
        db.commit()
        statuses = []
        for _ in range(3):  # each verify logs a read, which must not move the anchor over the removed events
            body = self.client.get("/audit/verify").json()
            self.assertFalse(body["ok"])
            statuses.append(body["anchor"]["status"])
        # first the chain is shorter than the anchor; once reads re-grow it, the hash at the anchor's sequence differs
        self.assertEqual(statuses, ["tail_truncated", "head_mismatch", "head_mismatch"])
        self.assertEqual(json.loads(Path(self.db_path + ".audit-head").read_text())["sequence"], 5)

    def test_the_export_head_matches_the_anchor_after_the_read_is_logged(self) -> None:
        d = self.decide("S1")
        export = self.client.get(f"/decisions/{d['id']}/audit/export").json()
        anchor = json.loads(Path(self.db_path + ".audit-head").read_text())
        self.assertEqual((export["head"]["sequence"], export["head"]), (6, anchor))


if __name__ == "__main__":
    unittest.main()
