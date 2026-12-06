"""Optional shared-token authorization (Issue #208).

When `API_TOKEN` is set every route except `/health` needs `Authorization: Bearer <token>`. When it is not set the API
is open, as before. This is one shared secret, not user accounts or roles, and it does not protect a connection that is
not encrypted (run behind TLS if the server is reachable by others).
"""
import hmac

from fastapi import Request

from backend.app.errors import AppError


def require_token(request: Request) -> None:
    configured = request.app.state.settings.api_token
    if configured is None:
        return
    header = request.headers.get("authorization", "")
    scheme, _, supplied = header.partition(" ")
    expected = configured.get_secret_value().encode()
    # Compare bytes in constant time; a missing header compares against an empty value and fails the same way.
    ok = scheme.lower() == "bearer" and hmac.compare_digest(supplied.strip().encode(), expected)
    if not ok:
        raise AppError("unauthorized", "a valid bearer token is required", 401)
