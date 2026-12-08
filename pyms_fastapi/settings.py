from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Service configuration, read from the environment and ``.env``. Subclass to add your own."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "microservice"
    artifact_version: str = "unknown"
    base_path: str = ""
    log_level: str = "INFO"
    docs_enabled: bool = True
    cors_origins: list[str] = []
    # Off by default: request bodies usually carry personal data.
    log_payload: bool = False
    sensitive_fields: list[str] = []

    @property
    def prefix(self) -> str:
        """``base_path`` normalised to ``""`` or ``"/segment"``."""
        path = self.base_path.strip("/")
        return f"/{path}" if path else ""
