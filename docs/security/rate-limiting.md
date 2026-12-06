# Rate limiting

Issue #209 (Phase 10). Code: `backend/app/api/ratelimit.py`. Tests: `backend/tests/test_rate_limit.py` (9 tests).

## Behavior
- `RATE_LIMIT_PER_MINUTE` (integer, 0 to 1,000,000). `0`, the default, turns it off.
- Fixed window of 60 seconds per client address (the socket peer address). The first request opens the window; request number limit + 1 inside the window gets 429 `{"error": {"code": "rate_limited", ...}}` with a `Retry-After` header (seconds left in the window, at least 1). The next request after the window starts a new window.
- `/health` is not limited. Everything else is, including requests that fail authorization (the limiter runs first, so a flood of wrong tokens is limited too) and requests that are rejected for size.
- When more than 10,000 clients are tracked, windows older than 60 seconds are dropped.

## Measured (2026-12-06, Windows 11, Python 3.14)
9 tests passed with an injected clock and through the API: the 429 and its `Retry-After` value (61 at the start of a window, 11 after 50 seconds), reset after the window, separate counts per client, health and a zero limit unlimited, cleanup of old windows, off by default, 401 attempts counted, a negative setting refused at startup. Full backend suite passed. No load test was run and no request rate was measured.

## Limits
State is per process: several workers each allow the full limit, and a restart clears it. A fixed window allows up to twice the limit across a window boundary. Behind a reverse proxy all requests share the proxy's address, because `X-Forwarded-For` is not trusted (it can be forged), so limit at the proxy then. A client that opens many connections from many addresses is not stopped. The limit counts requests, not their cost: a single decision run costs far more than a health read. Memory use is bounded by about 10,000 tracked clients.
