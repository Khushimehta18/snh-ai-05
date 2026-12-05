import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.db.connection import session
from backend.app.evidence import generator as g
from backend.app.evidence.extract import extract_evidence
from backend.app.llm.recorded import RecordedProvider
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)


def payload(key: str) -> dict[str, Any]:
    a = next(x for x in g.core_scenarios() if x.key == key)
    return {
        "stated_income": a.stated_income,
        "requested_amount": a.requested_amount,
        "documents": [
            {
                "doc_type": d.doc_type, "content": d.content, "free_text": d.free_text,
                "source_timestamp": d.source_timestamp, "source": {"name": d.doc_type, "source_type": d.doc_type},
            }
            for d in a.documents
        ],
    }


class GraphTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db_path = str(Path(tmp.name) / "t.db")
        self.client = TestClient(create_app(Settings(_env_file=None, database_path=self.db_path)))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        r = self.client.post("/applications", json=payload("S2")).json()
        self.app_id = r["application_id"]
        self.ids = [e["evidence_id"] for e in r["evidence"]]  # payslip, bank statement, identity document

    def edge(self, a: int, b: int, relation: str = "contradicts", app_id: int | None = None) -> Any:
        body = {"from_evidence_id": a, "to_evidence_id": b, "relation": relation, "created_by": "test"}
        return self.client.post(f"/applications/{app_id or self.app_id}/edges", json=body)

    def test_graph_of_a_new_application_has_evidence_and_no_edges(self) -> None:
        r = self.client.get(f"/applications/{self.app_id}/graph")
        self.assertEqual(r.status_code, 200)
        graph = r.json()
        self.assertEqual(graph["application"]["id"], self.app_id)
        self.assertEqual([e["doc_type"] for e in graph["evidence"]], ["payslip", "bank_statement", "id_document"])
        self.assertEqual(graph["edges"], [])
        self.assertTrue(all(e["status"] == "raw" and e["interpretations"] == [] for e in graph["evidence"]))

    def test_every_relation_can_be_stored_and_read_back(self) -> None:
        a, b = self.ids[0], self.ids[1]
        for relation in ("supports", "contradicts", "duplicates", "derived_from"):
            r = self.edge(a, b, relation)
            self.assertEqual(r.status_code, 201, relation)
            self.assertEqual((r.json()["relation"], r.json()["created_by"]), (relation, "test"))
        edges = self.client.get(f"/applications/{self.app_id}/graph").json()["edges"]
        self.assertEqual([e["relation"] for e in edges], ["supports", "contradicts", "duplicates", "derived_from"])
        self.assertEqual({(e["from_evidence_id"], e["to_evidence_id"]) for e in edges}, {(a, b)})

    def test_graph_shows_status_reliability_and_interpretations(self) -> None:
        self.client.post(f"/applications/{self.app_id}/verify")
        with session(self.db_path) as db:
            provider = RecordedProvider.from_file("backend/tests/fixtures/recorded_evidence_extractions.json")
            extract_evidence(db, provider, self.ids[1])
        evidence = {e["id"]: e for e in self.client.get(f"/applications/{self.app_id}/graph").json()["evidence"]}
        self.assertTrue(all(e["status"] == "verified" for e in evidence.values()))
        bank = evidence[self.ids[1]]
        self.assertEqual(bank["reliability"], 0.9)
        self.assertIn("proposal", bank["reliability_basis"].lower())
        self.assertEqual(bank["interpretations"][0]["fields"]["income"], 38000.0)
        self.assertEqual(bank["interpretations"][0]["provider"], "recorded")
        self.assertEqual(evidence[self.ids[0]]["interpretations"], [])

    def test_bad_edges_are_rejected_in_the_error_shape(self) -> None:
        other = self.client.post("/applications", json=payload("S1")).json()
        foreign = other["evidence"][0]["evidence_id"]
        a, b = self.ids[0], self.ids[1]
        cases = [
            (self.edge(a, a), 422, "validation_error"),  # to itself
            (self.edge(a, b, "causes"), 422, "validation_error"),  # unknown relation
            (self.edge(a, foreign), 422, "invalid_edge"),  # evidence of another application
            (self.edge(a, 9999), 422, "invalid_edge"),  # unknown evidence
            (self.edge(a, b, app_id=9999), 404, "not_found"),
        ]
        for r, status, code in cases:
            self.assertEqual((r.status_code, r.json()["error"]["code"]), (status, code), r.text)
        self.assertEqual(self.edge(a, b, "supports").status_code, 201)
        again = self.edge(a, b, "supports")
        self.assertEqual((again.status_code, again.json()["error"]["code"]), (409, "edge_exists"))
        self.assertEqual(len(self.client.get(f"/applications/{self.app_id}/graph").json()["edges"]), 1)
        self.assertEqual(self.client.get(f"/applications/{other['application_id']}/graph").json()["edges"], [])

    def test_extra_fields_are_rejected(self) -> None:
        body = {"from_evidence_id": self.ids[0], "to_evidence_id": self.ids[1], "relation": "supports",
                "created_by": "t", "application_id": 5}
        self.assertEqual(self.client.post(f"/applications/{self.app_id}/edges", json=body).status_code, 422)

    def test_unknown_application_graph_is_404(self) -> None:
        r = self.client.get("/applications/9999/graph")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (404, "not_found"))


if __name__ == "__main__":
    unittest.main()
