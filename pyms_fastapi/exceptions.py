"""Domain exceptions, with the same contract as pyms-django-chassis."""

from dataclasses import dataclass
from dataclasses import field as dc_field
from enum import StrEnum


class TypeException(StrEnum):
    VALIDATION = "VALIDATION"
    BUSINESS = "BUSINESS"
    PERMISSION = "PERMISSION"
    TECHNICAL = "TECHNICAL"


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    EXCEPTION = "exception"


@dataclass(frozen=True, slots=True)
class ErrorDetail:
    code: str
    description: str = ""


@dataclass(frozen=True, slots=True)
class ErrorMessage:
    type: str = "ERROR"
    code: str = ""
    description: str = ""
    field: str = ""
    details: list[ErrorDetail] = dc_field(default_factory=list)


class DomainException(Exception):  # noqa: N818
    """Base class for business-rule errors. Override the class attributes in subclasses."""

    code: str = "domain_error"
    description: str = ""
    type: TypeException = TypeException.TECHNICAL
    log_level: LogLevel = LogLevel.EXCEPTION

    def __init__(
        self,
        code: str | None = None,
        description: str | None = None,
        field: str = "",
        details: list[ErrorDetail] | None = None,
    ) -> None:
        super().__init__(description or self.description)
        self.code = code or self.code
        self.description = description or self.description
        self.field = field
        self.details = details

    @property
    def messages(self) -> list[ErrorMessage]:
        if self.details:
            return [ErrorMessage(field=self.field, details=self.details)]
        return [ErrorMessage(code=self.code, description=self.description)]
