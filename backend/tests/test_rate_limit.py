"""In-process rate limiting (Issue #209)."""
import asyncio
import tempfile
import unittest
import warnings
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.types import Message, Scope

from backend.app.api.ratelimit import RateLimitMiddleware
from backend.app.config import Settings
from backend.app.main import create_app

warnings.filterwarnings("ignore", category=DeprecationWarning)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


async def ok_app(scope: Scope, receive: Any, send: Any) -> None:
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


def call(mw: RateLimitMiddleware, path: str = "/x", client: str = "1.1.1.1") -> tuple[int, dict[bytes, bytes], bytes]:
    sent: list[Message] = []

    async def send(message: Message) -> None:
        sent.append(message)

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    scope: Scope = {"type": "http", "path": path, "headers": [], "client": (client, 5000)}
    asyncio.run(mw(scope, receive, send))
    start = sent[0]
    return start["status"], dict(start["headers"]), b"".join(m.get("body", b"") for m in sent[1:])


class LimiterTests(unittest.TestCase):
    def test_requests_over_the_limit_get_429_with_retry_after_and_the_common_error_shape(self) -> None:
        clock = Clock()
        mw = RateLimitMiddleware(ok_app, limit=3, clock=clock)
        self.assertEqual([call(mw)[0] for _ in range(3)], [200, 200, 200])
        status, headers, body = call(mw)
        self.assertEqual(status, 429)
        self.assertEqual(headers[b"retry-after"], b"61")
        self.assertIn(b'"code":"rate_limited"', body)

    def test_retry_after_counts_down_and_the_window_resets(self) -> None:
        clock = Clock()
        mw = RateLimitMiddleware(ok_app, limit=1, clock=clock)
        call(mw)
        clock.now += 50
        status, headers, _ = call(mw)
        self.assertEqual((status, headers[b"retry-after"]), (429, b"11"))
        clock.now += 10
        self.assertEqual(call(mw)[0], 200)

    def test_clients_are_counted_separately(self) -> None:
        mw = RateLimitMiddleware(ok_app, limit=1, clock=Clock())
        self.assertEqual(call(mw, client="1.1.1.1")[0], 200)
        self.assertEqual(call(mw, client="2.2.2.2")[0], 200)
        self.assertEqual(call(mw, client="1.1.1.1")[0], 429)

    def test_health_and_a_zero_limit_are_not_limited(self) -> None:
        mw = RateLimitMiddleware(ok_app, limit=1, clock=Clock())
        self.assertEqual([call(mw, "/health")[0] for _ in range(5)], [200] * 5)
        off = RateLimitMiddleware(ok_app, limit=0, clock=Clock())
        self.assertEqual([call(off)[0] for _ in range(5)], [200] * 5)

    def test_old_windows_are_dropped_when_many_clients_are_tracked(self) -> None:
        clock = Clock()
        mw = RateLimitMiddleware(ok_app, limit=5, clock=clock)
        for i in range(10_001):
            mw.windows[f"old-{i}"] = (clock.now - 120, 1)
        call(mw, client="new")
        self.assertEqual(list(mw.windows), ["new"])


class AppTests(unittest.TestCase):
    def client(self, limit: int) -> TestClient:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = Settings(_env_file=None, database_path=str(Path(tmp.name) / "r.db"), rate_limit_per_minute=limit)
        client = TestClient(create_app(settings), raise_server_exceptions=False)
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        return client

    def test_disabled_by_default(self) -> None:
        self.assertEqual(Settings(_env_file=None).rate_limit_per_minute, 0)
        client = self.client(0)
        self.assertEqual({client.get("/feedback/summary").status_code for _ in range(30)}, {200})

    def test_the_api_returns_429_after_the_limit_and_health_stays_open(self) -> None:
        client = self.client(4)
        codes = [client.get("/feedback/summary").status_code for _ in range(6)]
        self.assertEqual(codes, [200, 200, 200, 200, 429, 429])
        r = client.get("/feedback/summary")
        self.assertIn("retry-after", r.headers)
        self.assertEqual(r.json()["error"]["code"], "rate_limited")
        self.assertEqual(client.get("/health").status_code, 200)

    def test_it_limits_unauthorized_attempts_too(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings = Settings(
            _env_file=None, database_path=str(Path(tmp.name) / "r.db"), rate_limit_per_minute=3, api_token="x" * 20
        )
        with TestClient(create_app(settings), raise_server_exceptions=False) as client:
            bad = {"Authorization": "Bearer no"}
            codes = [client.get("/feedback/summary", headers=bad).status_code for _ in range(5)]
        self.assertEqual(codes, [401, 401, 401, 429, 429])

    def test_a_negative_limit_is_refused_at_startup(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, rate_limit_per_minute=-1)


if __name__ == "__main__":
    unittest.main()
