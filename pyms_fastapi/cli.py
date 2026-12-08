"""``pyms-fastapi startproject NAME``: a service skeleton with a layered module."""

import argparse
import sys
from pathlib import Path

from pyms_fastapi import __version__

PYPROJECT = """[project]
name = "{name}"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = ["pyms-fastapi-chassis>={version}"]

[dependency-groups]
dev = ["pytest>=8.0", "httpx>=0.27"]

[tool.pytest.ini_options]
pythonpath = ["."]
"""

MAIN = """from apps.{module}.api.v1.router import router
from pyms_fastapi import create_app

app = create_app(routers=[router])
"""

ROUTER = """from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/{module}", tags=["{module}"])


@router.get("/")
async def list_{module}() -> list[str]:
    return []
"""

TEST = """from fastapi.testclient import TestClient

from main import app


def test_service_starts() -> None:
    client = TestClient(app)
    assert client.get("/health-check/").status_code == 200
    assert client.get("/api/v1/{module}/").json() == []
"""


def start_project(name: str, module: str, parent: Path) -> Path:
    if not module.isidentifier() or not name.replace("-", "_").isidentifier():
        msg = "Project and module names may only use letters, digits, '_' and (project only) '-'."
        raise ValueError(msg)
    root = parent / name
    if root.exists():
        msg = f"{root} already exists."
        raise ValueError(msg)

    app = f"apps/{module}"
    files = {
        "pyproject.toml": PYPROJECT.format(name=name, version=__version__),
        "main.py": MAIN.format(module=module),
        ".env": f"SERVICE_NAME={name}\nLOG_LEVEL=INFO\n",
        ".gitignore": ".venv/\n__pycache__/\n.env\n",
        "tests/test_service.py": TEST.format(module=module),
        "apps/__init__.py": "",
        f"{app}/__init__.py": "",
        f"{app}/api/__init__.py": "",
        f"{app}/api/v1/__init__.py": "",
        f"{app}/api/v1/router.py": ROUTER.format(module=module),
        **{f"{app}/{layer}/__init__.py": "" for layer in ("application", "domain", "infrastructure")},
    }
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="pyms-fastapi")
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("startproject", help="Create a new service")
    start.add_argument("name")
    start.add_argument("--module", default="items", help="First business module (default: items)")
    args = parser.parse_args(argv)
    try:
        root = start_project(args.name, args.module, Path.cwd())
    except ValueError as error:
        sys.exit(str(error))
    print(f"Created {root}\n  cd {args.name}\n  uv sync\n  uv run uvicorn main:app --reload")
