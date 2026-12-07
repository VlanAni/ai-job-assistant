from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    hirify_base_url: str = Field(
        default="https://hirify.me",
        validation_alias=AliasChoices("HIRIFY_BASE_URL", "hirify_base_url"),
    )
    hirify_max_pages: int = Field(
        default=5,
        validation_alias=AliasChoices("HIRIFY_MAX_PAGES", "hirify_max_pages"),
    )
    backend_url: str = Field(
        default="http://localhost:8080/api/v1",
        alias="BACKEND_URL",
    )
    backend_api_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "BACKEND_API_KEY",
            "PARSER_API_KEY",
            "backend_api_key",
            "parser_api_key",
        ),
    )
    poll_interval_seconds: int = Field(
        default=1800,
        validation_alias=AliasChoices(
            "POLL_INTERVAL_SECONDS",
            "POLL_INTERVAL",
            "poll_interval_seconds",
        ),
    )
    batch_size: int = Field(default=50, alias="BATCH_SIZE")
    state_storage_path: Path = Field(
        default=Path("data/state.sqlite"),
        validation_alias=AliasChoices(
            "STATE_STORAGE",
            "SQLITE_DB_PATH",
            "state_storage_path",
            "sqlite_db_path",
        ),
    )
    request_timeout: int = Field(default=30, alias="REQUEST_TIMEOUT")
    request_delay_seconds: float = Field(default=1.0, alias="REQUEST_DELAY_SECONDS")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def parser_api_key(self) -> str:
        return self.backend_api_key

    @property
    def sqlite_db_path(self) -> Path:
        return self.state_storage_path
