"""Trace identifiers from OpenTelemetry, B3 or W3C headers, or generated."""

import re
import secrets
from contextvars import ContextVar

trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")
span_id_var: ContextVar[str] = ContextVar("span_id", default="")

# Anything else is discarded: these values end up in logs and response headers.
_HEX = re.compile(r"[0-9a-f]{16}|[0-9a-f]{32}")


def ids_from_headers(headers: dict[str, str]) -> tuple[str, str]:
    trace_id = headers.get("x-b3-traceid", "")
    span_id = headers.get("x-b3-spanid", "")
    parts = headers.get("traceparent", "").split("-")
    if not trace_id and len(parts) == 4:
        trace_id, span_id = parts[1], parts[2]
    trace_id = trace_id.lower() if _HEX.fullmatch(trace_id.lower()) else secrets.token_hex(16)
    span_id = span_id.lower() if _HEX.fullmatch(span_id.lower()) else secrets.token_hex(8)
    return trace_id, span_id


def _current_span() -> tuple[str, str] | None:
    try:
        from opentelemetry import trace
    except ImportError:
        return None
    context = trace.get_current_span().get_span_context()
    return (f"{context.trace_id:032x}", f"{context.span_id:016x}") if context.trace_id else None


def get_trace_id() -> str:
    span = _current_span()
    return span[0] if span else trace_id_var.get()


def get_span_id() -> str:
    span = _current_span()
    return span[1] if span else span_id_var.get()
