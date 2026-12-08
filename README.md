# pyms-fastapi-chassis

FastAPI chassis for microservices, sibling of
[pyms-django-chassis](https://github.com/Darkvus/pyms-django-chassis).

## Install

```bash
pip install pyms-fastapi-chassis              # core
pip install "pyms-fastapi-chassis[postgres]"  # + SQLAlchemy and asyncpg
pip install "pyms-fastapi-chassis[monitoring]"  # + OpenTelemetry
```

## Start a service

```bash
pyms-fastapi startproject ms-orders --module orders
cd ms-orders && uv sync && uv run uvicorn main:app --reload
```

Or in an existing project:

```python
from pyms_fastapi import create_app

app = create_app(routers=[router])
```

## What you get

| Concern | Behaviour |
| --- | --- |
| Probes | `/health-check/`, `/readiness-check/`, `/version/` |
| Errors | `{"messages": [...], "trace_id": "..."}`; validation is 400; internals are never returned |
| Logs | JSON with service, version and trace; one line per request |
| Secrets | Passwords, tokens, cookies and API keys are masked |
| Tracing | Reads B3 or `traceparent`, returns `X-B3-TraceId` |

## Settings

Read from the environment or `.env`. Subclass `Settings` to add your own.

| Variable | Default | |
| --- | --- | --- |
| `SERVICE_NAME` | `microservice` | |
| `ARTIFACT_VERSION` | `unknown` | |
| `BASE_PATH` | empty | Prefix for every route |
| `LOG_LEVEL` | `INFO` | |
| `DOCS_ENABLED` | `true` | `/docs`, `/redoc`, `/openapi.json` |
| `CORS_ORIGINS` | `[]` | JSON list; CORS is off when empty |
| `LOG_PAYLOAD` | `false` | Log JSON request bodies. They may contain personal data |
| `SENSITIVE_FIELDS` | `[]` | Extra names to mask |

## Domain errors

```python
from pyms_fastapi import DomainException, TypeException


class OrderClosed(DomainException):
    code = "order_closed"
    type = TypeException.BUSINESS  # 400
```

## Database

```python
from contextlib import asynccontextmanager
from fastapi import Depends
from pyms_fastapi.db import BaseModel, Database

database = Database(url, read_url=None)


@asynccontextmanager
async def lifespan(app):
    yield
    await database.dispose()


app = create_app(readiness_checks={"database": database.ping}, lifespan=lifespan)


@router.get("/orders")
async def orders(session=Depends(database.read_session)): ...
```

`BaseModel` adds a UUID `id`, timestamps and soft delete. `obj.soft_delete()` hides a row from
queries; `session.delete(obj)` removes it. Migrations are up to you (Alembic works with `Base.metadata`).

## Not included yet

Multi-tenancy, authentication, cloud secret managers and metrics.
