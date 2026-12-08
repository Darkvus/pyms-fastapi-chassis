"""FastAPI chassis: cross-cutting concerns for microservices."""

from pyms_fastapi.app import create_app
from pyms_fastapi.exceptions import DomainException, ErrorDetail, ErrorMessage, LogLevel, TypeException
from pyms_fastapi.settings import Settings

__version__ = "0.1.0"

__all__ = [
    "DomainException",
    "ErrorDetail",
    "ErrorMessage",
    "LogLevel",
    "Settings",
    "TypeException",
    "create_app",
]
