"""JSON logs enriched with service metadata and trace context."""

import logging
from datetime import UTC, datetime
from typing import Any

from pythonjsonlogger.json import JsonFormatter

from pyms_fastapi.settings import Settings
from pyms_fastapi.tracing import get_span_id, get_trace_id


class ChassisJsonFormatter(JsonFormatter):
    def __init__(self, service: str, version: str) -> None:
        super().__init__("%(message)s")
        self.service = service
        self.version = version

    def add_fields(self, log_data: dict[str, Any], record: logging.LogRecord, message_dict: dict[str, Any]) -> None:
        super().add_fields(log_data, record, message_dict)
        log_data["timestamp"] = datetime.now(UTC).isoformat()
        log_data["severity"] = record.levelname
        log_data["service"] = self.service
        log_data["version"] = self.version
        if trace_id := get_trace_id():
            log_data["trace"] = trace_id
            log_data["span"] = get_span_id()


class _ChassisHandler(logging.StreamHandler):  # type: ignore[type-arg]
    pass


def configure_logging(settings: Settings) -> None:
    handler = _ChassisHandler()
    handler.setFormatter(ChassisJsonFormatter(settings.service_name, settings.artifact_version))
    root = logging.getLogger()
    # Replace only our own handler, so calling this twice does not duplicate lines.
    root.handlers = [h for h in root.handlers if not isinstance(h, _ChassisHandler)] + [handler]
    root.setLevel(settings.log_level.upper())
    # Uvicorn's access log prints raw query strings; the middleware logs requests instead.
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False
