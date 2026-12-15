from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    web3career_base_url: str = Field(
        default="https://web3.career",
        alias="WEB3CAREER_BASE_URL",
    )
    web3career_max_pages: int = Field(
        default=3,
        alias="WEB3CAREER_MAX_PAGES",
    )
    web3career_max_vacancy_age_days: int = Field(
        default=7,
        alias="WEB3CAREER_MAX_VACANCY_AGE_DAYS",
    )
    backend_url: str = Field(
        default="http://localhost:8080/api/v1",
        alias="BACKEND_URL",
    )
    parser_api_key: str = Field(
        default="test_parser_secret_key",
        alias="PARSER_API_KEY",
    )
    poll_interval_seconds: int = Field(
        default=1800,
        alias="POLL_INTERVAL_SECONDS",
    )
    request_delay_seconds: float = Field(
        default=1.0,
        alias="REQUEST_DELAY_SECONDS",
    )
    request_timeout: int = Field(
        default=30,
        alias="REQUEST_TIMEOUT",
    )
    batch_size: int = Field(
        default=50,
        alias="BATCH_SIZE",
    )
    sqlite_db_path: str = Field(
        default="data/state.sqlite",
        alias="SQLITE_DB_PATH",
    )
    log_level: str = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )
