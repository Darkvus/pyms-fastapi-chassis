import json
import logging

import pytest
from fastapi import APIRouter, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from pyms_fastapi import DomainException, Settings, TypeException, create_app
from pyms_fastapi.cli import start_project


class Login(BaseModel):
    user: str
    password: int


class NotAllowed(DomainException):
    code = "not_allowed"
    description = "internal detail"
    type = TypeException.PERMISSION


router = APIRouter()


@router.post("/login")
async def login(data: Login) -> dict[str, str]:
    return {"user": data.user}


@router.get("/forbidden")
async def forbidden() -> None:
    raise NotAllowed()


@router.get("/boom")
async def boom() -> None:
    raise RuntimeError("secret internal state")


@router.get("/teapot")
async def teapot() -> None:
    raise HTTPException(401, "no", {"WWW-Authenticate": "Bearer"})


def client(**settings: object) -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, **settings), routers=[router]))


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def logs():
    capture = _Capture()
    logger = logging.getLogger("pyms_fastapi")
    logger.addHandler(capture)
    yield capture.records
    logger.removeHandler(capture)


def test_probes_respect_base_path() -> None:
    http = client(base_path="/orders/", artifact_version="1.2.3")
    assert http.get("/orders/health-check/").text == "OK"
    assert http.get("/orders/version/").json() == {"version": "1.2.3"}
    assert http.post("/orders/login", json={"user": "a", "password": 1}).status_code == 200


def test_readiness_reports_failures() -> None:
    async def fine() -> None:
        pass

    def broken() -> None:
        raise ConnectionError("db down")

    app = create_app(Settings(_env_file=None), readiness_checks={"cache": fine, "db": broken})
    response = TestClient(app).get("/readiness-check/")
    assert (response.status_code, response.json()) == (503, {"cache": "ok", "db": "error"})


def test_errors_share_one_format_without_leaking() -> None:
    http = client()
    invalid = http.post("/login", json={"user": "a", "password": "hunter2"})
    assert invalid.status_code == 400
    assert invalid.json()["messages"][0]["field"] == "password"
    assert "hunter2" not in invalid.text

    denied = http.get("/forbidden")
    assert denied.status_code == 403
    assert denied.json()["messages"][0]["code"] == "not_allowed"
    assert "internal detail" not in denied.text

    crash = http.get("/boom")
    assert crash.status_code == 500
    assert "secret internal state" not in crash.text
    assert crash.json()["trace_id"] == crash.headers["x-b3-traceid"]

    assert http.get("/nope").json()["messages"][0]["code"] == "not_found"
    assert http.get("/teapot").headers["www-authenticate"] == "Bearer"


def test_trace_id_is_propagated_only_when_valid() -> None:
    http = client()
    trace = "463ac35c9f6413ad48485a3953bb6124"
    assert http.get("/nope", headers={"X-B3-TraceId": trace}).json()["trace_id"] == trace
    assert http.get("/nope", headers={"X-B3-TraceId": "<script>"}).json()["trace_id"] != "<script>"


@pytest.mark.parametrize("log_payload", [False, True])
def test_secrets_never_reach_the_logs(logs: list[logging.LogRecord], log_payload: bool) -> None:
    client(log_payload=log_payload, sensitive_fields=["iban"]).post(
        "/login?access_token=SECRET1&page=2",
        json={"user": "ana", "password": 12345678, "nested": [{"api_key": "SECRET2", "iban": "SECRET3"}]},
        headers={"Authorization": "Bearer SECRET4", "Cookie": "sid=SECRET5", "X-Api-Key": "SECRET6"},
    )
    (record,) = [r for r in logs if r.getMessage() == "REQUEST"]
    logged = json.dumps(record.__dict__, default=str)
    assert "SECRET" not in logged
    assert "12345678" not in logged
    assert "page=2" in record.query
    assert hasattr(record, "payload") is log_payload


def test_cors_is_closed_unless_configured() -> None:
    origin = {"Origin": "https://example.com"}
    assert "access-control-allow-origin" not in client().get("/health-check/", headers=origin).headers
    allowed = client(cors_origins=["https://example.com"]).get("/boom", headers=origin)
    assert allowed.headers["access-control-allow-origin"] == "https://example.com"


def test_startproject_validates_names(tmp_path) -> None:
    assert (start_project("my-service", "orders", tmp_path) / "apps/orders/domain").is_dir()
    for name, module in [("../escape", "orders"), ("ok", "bad-module"), ("my-service", "orders")]:
        with pytest.raises(ValueError, match="."):
            start_project(name, module, tmp_path)
