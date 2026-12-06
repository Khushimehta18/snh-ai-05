"""In-process fixed-window rate limiting per client address (Issue #209).

Off unless `RATE_LIMIT_PER_MINUTE` is above 0. State lives in this process only: it is not shared between workers or
restarts. The client is the socket peer address; `X-Forwarded-For` is not trusted, so behind a reverse proxy every
request looks like one client (limit at the proxy instead). `/health` is not limited.
"""
import time
from collections.abc import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

WINDOW_SECONDS = 60.0
MAX_TRACKED_CLIENTS = 10_000


class RateLimitMiddleware:
    def __init__(
        self, app: ASGIApp, limit: int, clock: Callable[[], float] = time.monotonic, window: float = WINDOW_SECONDS
    ) -> None:
        self.app, self.limit, self.clock, self.window = app, limit, clock, window
        self.windows: dict[str, tuple[float, int]] = {}  # client -> (window start, requests in the window)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self.limit <= 0 or scope["path"] == "/health":
            await self.app(scope, receive, send)
            return
        client = (scope.get("client") or ("unknown", 0))[0]
        now = self.clock()
        start, count = self.windows.get(client, (now, 0))
        if now - start >= self.window:
            start, count = now, 0
        if count >= self.limit:
            await self._reject(send, max(1, int(start + self.window - now) + 1))
            return
        self.windows[client] = (start, count + 1)
        if len(self.windows) > MAX_TRACKED_CLIENTS:
            self.windows = {c: w for c, w in self.windows.items() if now - w[0] < self.window}
        await self.app(scope, receive, send)

    async def _reject(self, send: Send, retry_after: int) -> None:
        body = b'{"error":{"code":"rate_limited","message":"too many requests, try again later","details":null}}'
        await send({"type": "http.response.start", "status": 429, "headers": [
            (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
            (b"retry-after", str(retry_after).encode())]})
        await send({"type": "http.response.body", "body": body})
