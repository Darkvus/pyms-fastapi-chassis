"""Turns every error into ``{"messages": [...], "trace_id": "..."}``."""

import logging
from collections.abc import Mapping
from dataclasses import asdict
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from pyms_fastapi.exceptions import DomainException, TypeException
from pyms_fastapi.tracing import get_trace_id

logger = logging.getLogger(__name__)

STATUS_MAP = {
    TypeException.VALIDATION: 400,
    TypeException.BUSINESS: 400,
    TypeException.PERMISSION: 403,
    TypeException.TECHNICAL: 500,
}


def error_response(
    messages: list[dict[str, Any]], status: int, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    return JSONResponse({"messages": messages, "trace_id": get_trace_id()}, status, headers)


async def _domain(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainException)
    getattr(logger, exc.log_level.value)("DomainException: %s - %s", exc.code, exc.description, exc_info=exc)
    messages = [asdict(message) for message in exc.messages]
    for message in messages:
        # Descriptions of domain errors are for the logs, not for the client.
        if not message["details"]:
            message["description"] = ""
    return error_response(messages, STATUS_MAP[exc.type])


async def _validation(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    fields: dict[str, list[dict[str, str]]] = {}
    for error in exc.errors():
        location = error["loc"][1:] or error["loc"]
        name = ".".join(str(part) for part in location)
        # ``input`` is left out on purpose: it would echo passwords back.
        fields.setdefault(name, []).append({"code": error["type"], "description": error["msg"]})
    return error_response([{"type": "INFO", "field": name, "details": d} for name, d in fields.items()], 400)


async def _http(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    code = HTTPStatus(exc.status_code).name.lower()
    message = {"type": "ERROR", "code": code, "description": str(exc.detail)}
    return error_response([message], exc.status_code, exc.headers)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainException, _domain)
    app.add_exception_handler(RequestValidationError, _validation)
    app.add_exception_handler(HTTPException, _http)
