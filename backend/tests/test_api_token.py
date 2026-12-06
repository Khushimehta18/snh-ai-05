"""Optional bearer token (Issue #208)."""
import json
import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend.app.config import Settings
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)
TOKEN = "T0KEN-" + "Zq8m" * 6  # fake
DOC = {"doc_type": "payslip", "content": {"income": 60000}, "free_text": "t", "source_timestamp": "2026-11-20",
       "source": {"name": "Acme", "source_type": "payslip"}}
BODY = {"stated_income": 60000, "requested_amount": 20000, "documents": [DOC]}
ROUTES: list[tuple[str, str, Any]] = [
    ("get", "/applications/1", None), ("post", "/applications", BODY), ("post", "/applications/1/verify", None),
    ("get", "/applications/1/evidence", None), ("get", "/applications/1/graph", None),
    ("post", "/applications/1/edges", {}), ("post", "/applications/1/decision", {}),
    ("get", "/applications/1/decision", None), ("get", "/applications/1/findings", None),
    ("get", "/applications/1/decisions", None), ("get", "/decisions/1/audit", None),
    ("get", "/decisions/1/audit/export", None), ("get", "/audit/verify", None),
    ("post", "/decisions/1/outcome", {"observed": "repaid"}), ("get", "/decisions/1/outcome", None),
    ("get", "/decisions/1/attribution", None), ("get", "/feedback/pending", None), ("get", "/feedback/summary", None),
]


class TokenTests(unittest.TestCase):
    def client(self, token: str | None) -> TestClient:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = Settings(_env_file=None, database_path=str(Path(tmp.name) / "t.db"), api_token=token)
        client = TestClient(create_app(settings), raise_server_exceptions=False)
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        return client

    def call(self, client: TestClient, method: str, path: str, body: Any, headers: dict[str, str] | None = None) -> Any:
        return client.request(method.upper(), path, json=body, headers=headers or {})

    def test_every_route_needs_the_token_when_one_is_set(self) -> None:
        client = self.client(TOKEN)
        for method, path, body in ROUTES:
            with self.subTest(route=f"{method} {path}"):
                r = self.call(client, method, path, body)
                self.assertEqual(r.status_code, 401, r.text[:120])
                self.assertEqual(set(r.json()["error"]), {"code", "message", "details"})
                self.assertEqual(r.json()["error"]["code"], "unauthorized")

    def test_wrong_malformed_and_empty_credentials_are_refused(self) -> None:
        client = self.client(TOKEN)
        headers = [
            {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}, {"Authorization": "Basic " + TOKEN},
            {"Authorization": "Bearer"}, {"Authorization": "Bearer "}, {"Authorization": "Bearer " + TOKEN + "x"},
            {"Authorization": "Bearer " + TOKEN[:-1]}, {"X-Token": TOKEN},
        ]
        for header in headers:
            with self.subTest(header=list(header.values())[0][:20]):
                self.assertEqual(client.get("/feedback/summary", headers=header).status_code, 401)

    def test_the_right_token_passes_on_reads_and_writes(self) -> None:
        client = self.client(TOKEN)
        auth = {"Authorization": f"Bearer {TOKEN}"}
        r = client.post("/applications", json=BODY, headers=auth)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(client.get("/applications/1", headers=auth).status_code, 200)
        self.assertEqual(client.get("/audit/verify", headers=auth).status_code, 200)
        self.assertEqual(client.get("/feedback/summary", headers={"authorization": f"bearer {TOKEN}"}).status_code, 200)

    def test_health_stays_open(self) -> None:
        self.assertEqual(self.client(TOKEN).get("/health").status_code, 200)

    def test_without_a_token_the_api_is_open(self) -> None:
        client = self.client(None)
        self.assertEqual(client.get("/feedback/summary").status_code, 200)
        self.assertEqual(self.client("").get("/feedback/summary").status_code, 200)
        self.assertEqual(self.client("   ").get("/feedback/summary").status_code, 200)

    def test_a_short_token_is_refused_at_startup(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, api_token="short")

    def test_the_token_is_not_in_settings_text_responses_or_audit_payloads(self) -> None:
        settings = Settings(_env_file=None, api_token=TOKEN)
        self.assertNotIn(TOKEN, repr(settings) + str(settings) + settings.model_dump_json())
        client = self.client(TOKEN)
        auth = {"Authorization": f"Bearer {TOKEN}"}
        texts = [client.get("/health").text, client.get("/openapi.json").text,
                 client.get("/applications/1", headers=auth).text, client.get("/audit/verify", headers=auth).text,
                 client.get("/feedback/summary", headers={"Authorization": "Bearer bad"}).text]
        self.assertNotIn(TOKEN, json.dumps(texts))
        self.assertNotIn(TOKEN, client.get("/decisions/1/audit/export", headers=auth).text)

    def test_the_comparison_is_constant_time(self) -> None:
        import inspect

        from backend.app.api import auth
        self.assertIn("compare_digest", inspect.getsource(auth))


if __name__ == "__main__":
    unittest.main()
