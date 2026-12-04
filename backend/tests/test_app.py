import io
import logging
import unittest
import warnings
from typing import Any

from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, ValidationError

from backend.app.config import Settings
from backend.app.errors import AppError
from backend.app.logging_setup import configure_logging
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)


def make(**kw: Any) -> Settings:
    return Settings(_env_file=None, **kw)


class Body(BaseModel):
    amount: float = Field(gt=0)


class AppTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app(make())

        @self.app.post("/echo")
        def echo(b: Body) -> dict[str, Any]:
            return b.model_dump()

        @self.app.get("/boom")
        def boom() -> dict[str, Any]:
            raise AppError("teapot", "I am a teapot", 418)

        @self.app.get("/crash")
        def crash() -> dict[str, Any]:
            raise RuntimeError("secret detail")

        self.client = TestClient(self.app, raise_server_exceptions=False)

    def test_health(self) -> None:
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_validation_error_is_structured(self) -> None:
        r = self.client.post("/echo", json={"amount": -1})
        self.assertEqual(r.status_code, 422)
        err = r.json()["error"]
        self.assertEqual(err["code"], "validation_error")
        self.assertEqual(err["details"][0]["loc"], ["body", "amount"])

    def test_unknown_route_and_wrong_method_use_error_shape(self) -> None:
        for r, status in ((self.client.get("/nope"), 404), (self.client.post("/health"), 405)):
            self.assertEqual(r.status_code, status)
            self.assertEqual(r.json()["error"]["code"], "http_error")
            self.assertNotIn("detail", r.json())

    def test_app_error_uses_its_code_and_status(self) -> None:
        r = self.client.get("/boom")
        self.assertEqual((r.status_code, r.json()["error"]["code"]), (418, "teapot"))

    def test_unhandled_error_hides_detail(self) -> None:
        logging.disable(logging.CRITICAL)  # the handler logs the traceback on purpose; keep test output readable
        self.addCleanup(logging.disable, logging.NOTSET)
        r = self.client.get("/crash")
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("secret detail", r.text)
        self.assertEqual(r.json()["error"]["code"], "internal_error")


class ConfigTests(unittest.TestCase):
    def test_defaults(self) -> None:
        s = make()
        self.assertEqual((s.llm_provider, s.log_level), ("recorded", "INFO"))

    def test_invalid_provider_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            make(llm_provider="other")

    def test_invalid_timeout_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            make(llm_timeout_seconds=0)

    def test_secret_not_in_repr_or_logs(self) -> None:
        s = make(gemini_api_key="sk-test-12345")
        self.assertNotIn("sk-test-12345", repr(s))
        self.assertNotIn("sk-test-12345", str(s.model_dump()))
        configure_logging("INFO")
        stream = io.StringIO()
        handler = logging.getLogger().handlers[0]
        assert isinstance(handler, logging.StreamHandler)
        handler.setStream(stream)
        logging.getLogger("t").info("settings %s", s)
        self.assertNotIn("sk-test-12345", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
