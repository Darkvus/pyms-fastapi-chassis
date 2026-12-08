"""Pure ASGI middleware: trace context, request log and last-resort error handling."""

import json
import logging
import time
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from pyms_fastapi.errors import error_response
from pyms_fastapi.redaction import redact, redact_query
from pyms_fastapi.settings import Settings
from pyms_fastapi.tracing import ids_from_headers, span_id_var, trace_id_var

logger = logging.getLogger("pyms_fastapi.requests")

MAX_LOGGED_BODY = 10_000


class ObservabilityMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings, quiet_paths: frozenset[str] = frozenset()) -> None:
        self.app = app
        self.log_payload = settings.log_payload
        self.sensitive = frozenset(name.lower() for name in settings.sensitive_fields)
        self.quiet_paths = quiet_paths

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope["headers"]}
        trace_id, span_id = ids_from_headers(headers)
        tokens = trace_id_var.set(trace_id), span_id_var.set(span_id)
        started = time.monotonic()
        status = 500
        sent = False
        body = bytearray()

        async def receive_wrapper() -> Message:
            message = await receive()
            if self.log_payload and message["type"] == "http.request" and len(body) <= MAX_LOGGED_BODY:
                body.extend(message.get("body", b""))
            return message

        async def send_wrapper(message: Message) -> None:
            nonlocal status, sent
            if message["type"] == "http.response.start":
                status, sent = message["status"], True
                message["headers"] = [*message.get("headers", []), (b"x-b3-traceid", trace_id.encode())]
            await send(message)

        try:
            try:
                await self.app(scope, receive_wrapper, send_wrapper)
            except Exception:
                logger.exception("Unhandled exception")
                if sent:
                    raise
                message = {"type": "ERROR", "code": "unknown_error", "description": "Internal Server Error"}
                await error_response([message], 500)(scope, receive, send_wrapper)
        finally:
            if scope["path"] not in self.quiet_paths:
                self._log(scope, headers, bytes(body), status, time.monotonic() - started)
            trace_id_var.reset(tokens[0])
            span_id_var.reset(tokens[1])

    def _log(self, scope: Scope, headers: dict[str, str], body: bytes, status: int, elapsed: float) -> None:
        data: dict[str, Any] = {
            "method": scope["method"],
            "path": scope["path"],
            "query": redact_query(scope["query_string"].decode("latin-1"), self.sensitive),
            "headers": redact(headers, self.sensitive),
            "status_code": status,
            "response_time_ms": round(elapsed * 1000, 2),
        }
        if self.log_payload and body and len(body) <= MAX_LOGGED_BODY:
            # Only JSON can be masked field by field; anything else is not logged.
            try:
                data["payload"] = redact(json.loads(body), self.sensitive)
            except (ValueError, UnicodeDecodeError):
                data["payload"] = ""
        logger.log(logging.ERROR if status >= 500 else logging.INFO, "REQUEST", extra=data)
