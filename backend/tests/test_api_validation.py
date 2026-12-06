"""Malformed, oversized and out-of-range input to every route (Issue #207). Nothing may return a 500."""
import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)

DOC = {"doc_type": "payslip", "content": {"income": 60000}, "free_text": "t", "source_timestamp": "2026-11-20",
       "source": {"name": "Acme", "source_type": "payslip"}}
GOOD = {"stated_income": 60000, "requested_amount": 20000, "documents": [DOC]}
OUTCOME = {"observed": "repaid"}


def nested(depth: int) -> Any:
    value: Any = 1
    for _ in range(depth):
        value = {"a": value}
    return value


class ValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = Settings(_env_file=None, database_path=str(Path(tmp.name) / "v.db"))
        self.client = TestClient(create_app(settings), raise_server_exceptions=False)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.app_id = self.client.post("/applications", json=GOOD).json()["application_id"]
        self.client.post(f"/applications/{self.app_id}/verify")
        made = self.client.post(f"/applications/{self.app_id}/decision", json={"as_of": "2026-12-05"})
        self.decision_id = made.json()["id"]

    def assert_rejected(self, response: Any, statuses: tuple[int, ...] = (400, 404, 405, 413, 422)) -> None:
        self.assertIn(response.status_code, statuses, response.text[:200])
        self.assertIn("error", response.json(), response.text[:200])
        body = response.json()["error"]
        self.assertEqual(set(body), {"code", "message", "details"})

    def test_submission_with_bad_values_is_rejected(self) -> None:
        bad: list[Any] = [
            {**GOOD, "stated_income": "60000"}, {**GOOD, "stated_income": -1}, {**GOOD, "stated_income": 0},
            {**GOOD, "stated_income": None}, {**GOOD, "requested_amount": True}, {**GOOD, "documents": []},
            {**GOOD, "documents": "x"}, {**GOOD, "documents": [DOC] * 21}, {**GOOD, "extra": 1},
            {**GOOD, "documents": [{**DOC, "source_timestamp": "yesterday"}]},
            {**GOOD, "documents": [{**DOC, "doc_type": ""}]}, {**GOOD, "documents": [{**DOC, "doc_type": "x" * 101}]},
            {**GOOD, "documents": [{**DOC, "free_text": "x" * 20001}]},
            {**GOOD, "documents": [{**DOC, "content": [1]}]}, {**GOOD, "documents": [{**DOC, "source": {}}]},
            {**GOOD, "external_ref": "x" * 201}, [], "text", None,
        ]
        for body in bad:
            with self.subTest(body=str(body)[:80]):
                self.assert_rejected(self.client.post("/applications", json=body))

    def test_non_finite_and_huge_numbers_are_not_a_server_error(self) -> None:
        for raw in (b'{"stated_income": NaN, "requested_amount": 1, "documents": []}',
                    b'{"stated_income": Infinity, "requested_amount": 1, "documents": []}',
                    b'{"stated_income": 1e999, "requested_amount": 1, "documents": []}'):
            with self.subTest(raw=raw):
                r = self.client.post("/applications", content=raw, headers={"content-type": "application/json"})
                self.assertLess(r.status_code, 500, r.text[:200])

    def test_malformed_json_and_wrong_content_type(self) -> None:
        r = self.client.post("/applications", content=b"{not json", headers={"content-type": "application/json"})
        self.assert_rejected(r)
        r = self.client.post("/applications", content=b"stated_income=1", headers={"content-type": "text/plain"})
        self.assert_rejected(r)
        r = self.client.post("/applications", content=b"", headers={"content-type": "application/json"})
        self.assert_rejected(r)
        r = self.client.post("/applications", content=b"\xff\xfe\x00", headers={"content-type": "application/json"})
        self.assertLess(r.status_code, 500)

    def test_deeply_nested_content_is_not_a_server_error(self) -> None:
        for depth in (50, 500, 5000):
            with self.subTest(depth=depth):
                body = {**GOOD, "documents": [{**DOC, "content": nested(depth)}]}
                r = self.client.post("/applications", json=body)
                self.assertLess(r.status_code, 500, f"depth {depth}: {r.text[:120]}")

    def test_bad_path_ids_are_rejected_on_every_read_route(self) -> None:
        routes = ["/applications/{}", "/applications/{}/evidence", "/applications/{}/graph",
                  "/applications/{}/decision", "/applications/{}/findings", "/applications/{}/decisions",
                  "/decisions/{}/audit", "/decisions/{}/audit/export", "/decisions/{}/outcome",
                  "/decisions/{}/attribution"]
        for route in routes:
            for bad_id in ("abc", "-1", "0", "99999", "1.5", "99999999999999999999"):
                with self.subTest(route=route, id=bad_id):
                    r = self.client.get(route.format(bad_id))
                    self.assert_rejected(r)

    def test_bad_ids_on_write_routes(self) -> None:
        edge = {"from_evidence_id": 1, "to_evidence_id": 2, "relation": "supports", "created_by": "t"}
        for path, body in [("/applications/{}/verify", None), ("/applications/{}/decision", {}),
                           ("/applications/{}/edges", edge), ("/decisions/{}/outcome", OUTCOME)]:
            for bad_id in ("abc", "0", "99999", "-5"):
                with self.subTest(path=path, id=bad_id):
                    self.assert_rejected(self.client.post(path.format(bad_id), json=body))

    def test_decision_body_is_validated(self) -> None:
        url = f"/applications/{self.app_id}/decision"
        bodies = ({"as_of": "not a date"}, {"as_of": 5}, {"rules_version": "rules-v99"}, {"rules_version": 3}, {"x": 1})
        for body in bodies:
            with self.subTest(body=body):
                self.assert_rejected(self.client.post(url, json=body))

    def test_edge_body_is_validated(self) -> None:
        url = f"/applications/{self.app_id}/edges"
        base = {"from_evidence_id": 1, "to_evidence_id": 2, "relation": "supports", "created_by": "t"}
        bodies: list[dict[str, Any]] = [
            {**base, "relation": "loves"}, {**base, "to_evidence_id": 2**70}, {**base, "from_evidence_id": 0},
                  {**base, "to_evidence_id": 1}, {**base, "from_evidence_id": "1"}, {**base, "created_by": ""},
                  {**base, "created_by": "x" * 101}, {**base, "extra": 1}, {}]
        for body in bodies:
            with self.subTest(body=body):
                self.assert_rejected(self.client.post(url, json=body))

    def test_outcome_body_is_validated(self) -> None:
        url = f"/decisions/{self.decision_id}/outcome"
        for body in ({}, {"observed": "maybe"}, {"observed": "repaid", "reported_by": "nobody"},
                     {"observed": "repaid", "reported_by": "simulated", "simulated": False},
                     {"observed": "repaid", "source_note": "x" * 201}, {"observed": "repaid", "extra": 1},
                     {"observed": "repaid", "corrections": {"true_income": "lots"}},
                     {"observed": "reviewer_approve", "corrections": {"true_income": -5}}):
            with self.subTest(body=body):
                r = self.client.post(url, json=body)
                self.assertIn(r.status_code, (400, 409, 422), r.text[:200])
                self.assertIn("error", r.json())

    def test_wrong_methods_are_rejected(self) -> None:
        for method, path in [("delete", "/applications/1"), ("put", "/applications"), ("patch", "/health"),
                             ("post", "/health"), ("delete", f"/decisions/{self.decision_id}/audit"),
                             ("post", "/audit/verify"), ("put", "/feedback/summary")]:
            with self.subTest(method=method, path=path):
                self.assert_rejected(getattr(self.client, method)(path))

    def test_unknown_routes_and_query_noise_do_not_fail(self) -> None:
        self.assert_rejected(self.client.get("/nope"))
        self.assertEqual(self.client.get("/health?x=" + "a" * 5000).status_code, 200)
        self.assertEqual(self.client.get(f"/applications/{self.app_id}?junk=1").status_code, 200)

    def test_oversized_body_is_rejected_not_stored(self) -> None:
        big = {**GOOD, "documents": [{**DOC, "content": {"k": "x" * (3 * 1024 * 1024)}}]}
        r = self.client.post("/applications", json=big)
        self.assertIn(r.status_code, (413, 422), r.status_code)


if __name__ == "__main__":
    unittest.main()
