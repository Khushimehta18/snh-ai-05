"""The configured API key must not appear in logs, errors, health output, the settings text or audit payloads (#206)."""
import io
import json
import logging
import tempfile
import unittest
import warnings
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.audit.chain import list_events
from backend.app.config import Settings
from backend.app.db.connection import session
from backend.app.logging_setup import configure_logging
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)
KEY = "TESTKEY-" + "Q7x9" * 8  # fake, never a real key


class SecretHandlingTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "s.db")
        self.settings = Settings(_env_file=None, database_path=self.path, gemini_api_key=KEY, log_level="DEBUG")  # type: ignore[arg-type]
        self.stream = io.StringIO()

    def test_key_is_not_in_the_settings_text(self) -> None:
        self.assertNotIn(KEY, repr(self.settings))
        self.assertNotIn(KEY, str(self.settings))
        self.assertNotIn(KEY, self.settings.model_dump_json())

    def test_key_is_not_in_responses_logs_or_audit_events(self) -> None:
        app = create_app(self.settings)
        handler = logging.StreamHandler(self.stream)
        handler.setFormatter(logging.getLogger().handlers[0].formatter)
        logging.getLogger().addHandler(handler)
        self.addCleanup(logging.getLogger().removeHandler, handler)
        responses = []
        with TestClient(app) as client:
            responses.append(client.get("/health"))
            responses.append(client.get("/applications/999"))  # error path
            responses.append(client.post("/applications", json={"stated_income": "x"}))  # validation error
            responses.append(client.get("/audit/verify"))
            responses.append(client.get("/openapi.json"))
        for r in responses:
            self.assertNotIn(KEY, r.text)
        self.assertNotIn(KEY, self.stream.getvalue())
        with session(self.path) as db:
            self.assertNotIn(KEY, json.dumps([e.payload for e in list_events(db)]))

    def test_log_formatter_has_no_secret_fields(self) -> None:
        configure_logging("INFO")
        self.addCleanup(configure_logging, "INFO")
        record = logging.LogRecord("x", logging.INFO, "f", 1, "message %s", ("a",), None)
        fields = json.loads(logging.getLogger().handlers[0].format(record)).keys()
        self.assertEqual(set(fields), {"level", "logger", "message"})


if __name__ == "__main__":
    unittest.main()
