"""Masking of secrets before anything is logged."""

import re
from typing import Any
from urllib.parse import parse_qsl, urlencode

MASK = "***"
SENSITIVE_NAMES = re.compile(
    r"passw|pwd|secret|token|authorization|cookie|api[-_]?key|session|credential|signature",
    re.IGNORECASE,
)


def _is_sensitive(name: str, extra: frozenset[str]) -> bool:
    return bool(SENSITIVE_NAMES.search(name)) or name.lower() in extra


def redact(value: Any, extra: frozenset[str] = frozenset()) -> Any:
    if isinstance(value, dict):
        return {k: MASK if _is_sensitive(str(k), extra) else redact(v, extra) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(item, extra) for item in value]
    return value


def redact_query(query: str, extra: frozenset[str] = frozenset()) -> str:
    pairs = parse_qsl(query, keep_blank_values=True)
    return urlencode([(k, MASK if _is_sensitive(k, extra) else v) for k, v in pairs], safe="*")
