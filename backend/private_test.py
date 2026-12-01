"""Fail-closed ASGI entry point for the isolated Android test deployment."""

import hmac
import os
import re

_ACCESS_HEADER = b"x-statebound-test-key"
_KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,128}\Z")
_TEST_DB = "statebound_private_test"
_TEST_LIMITS = {
    "PROVIDER_ATTEMPTS_PER_ACTION": "1",
    "PROVIDER_GLOBAL_ATTEMPT_MAX": "2",
    "PROVIDER_GLOBAL_ATTEMPT_WINDOW_SEC": "86400",
    "PROVIDER_GLOBAL_CONCURRENT": "1",
    "RATE_LIMIT_GLOBAL_CONCURRENT": "1",
    "MATURE_RENDERER_ENABLED": "false",
    "ENABLE_MATURE_CONTENT": "false",
    "ENABLE_DEBUG_PANEL": "false",
}


class PrivateTestGate:
    def __init__(self, downstream, key: str):
        if not _KEY_PATTERN.fullmatch(key):
            raise ValueError("Statebound test access key must be 32–128 URL-safe characters")
        self.downstream = downstream
        self.key = key.encode("ascii")

    async def __call__(self, scope, receive, send):
        scope_type = scope["type"]
        if scope_type == "lifespan":
            await self.downstream(scope, receive, send)
            return
        if scope_type == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        path = scope.get("path", "")
        if path == "/healthz" and scope.get("method") == "GET":
            await self._reply(send, 200, b'{"status":"ok"}')
            return
        # Do not expose administrative or documentation routes on this entry point.
        if not path.startswith("/api/") or path == "/api/admin" or path.startswith("/api/admin/"):
            await self._reply(send, 404, b'{"detail":"Not found"}')
            return
        headers = scope.get("headers", [])
        values = [value for name, value in headers if name.lower() == _ACCESS_HEADER]
        if len(values) != 1 or not hmac.compare_digest(values[0], self.key):
            await self._reply(send, 401, b'{"detail":"Statebound test access required"}')
            return
        # The application does not need to see or log the gate credential.
        forwarded = dict(scope, headers=[(name, value) for name, value in headers if name.lower() != _ACCESS_HEADER])
        await self.downstream(forwarded, receive, send)

    @staticmethod
    async def _reply(send, status, body):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store")]})
        await send({"type": "http.response.body", "body": body})


def create_app():
    """Run via `uvicorn private_test:create_app --factory`, not the normal PC entry point."""
    key = os.environ.get("STATEBOUND_TEST_ACCESS_KEY", "")
    if not _KEY_PATTERN.fullmatch(key):
        raise RuntimeError("Set a valid STATEBOUND_TEST_ACCESS_KEY before starting this service")
    if os.environ.get("DB_NAME") != _TEST_DB:
        raise RuntimeError("Use the isolated statebound_private_test database for this entry point")
    for name, expected in _TEST_LIMITS.items():
        if os.environ.get(name, expected) != expected:
            raise RuntimeError(f"Private test requires {name}={expected}")
        os.environ[name] = expected
    from server import app

    return PrivateTestGate(app, key)
