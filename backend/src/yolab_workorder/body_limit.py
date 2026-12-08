"""Bound API bodies before FastAPI parses JSON or resolves dependencies."""

import os

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def configured_limit() -> int:
    limit = int(os.environ.get("API_MAX_BODY_BYTES", "65536"))
    if limit <= 0:
        raise ValueError("API_MAX_BODY_BYTES must be positive")
    return limit


class BodyLimit:
    def __init__(self, app: ASGIApp, prefix: str, limit: int):
        self.app = app
        self.prefix = prefix
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not (
            scope["path"] == self.prefix or scope["path"].startswith(self.prefix + "/")
        ):
            return await self.app(scope, receive, send)

        upload = (
            scope.get("method") == "POST" and scope["path"] == self.prefix + "/imports"
        )
        limit = 5 * 1024 * 1024 if upload else self.limit
        rejected = JSONResponse({"detail": "payload_too_large"}, 413)
        for name, raw in scope["headers"]:
            if name.lower() == b"content-length":
                try:
                    if not raw.isdigit():
                        raise ValueError
                    declared = int(raw)
                except ValueError:
                    return await JSONResponse({"detail": "invalid_input"}, 400)(
                        scope, receive, send
                    )
                if declared > limit:
                    return await rejected(scope, receive, send)

        # Count bytes even for missing or understated Content-Length. Check before copying.
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > limit:
                return await rejected(scope, receive, send)
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        pending = True

        async def replay() -> Message:
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
