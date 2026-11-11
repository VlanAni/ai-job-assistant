from src.config import Settings


def test_default_settings():
    settings = Settings()
    assert settings.web3career_base_url == "https://web3.career"
    assert settings.web3career_max_pages == 3
    assert settings.web3career_max_vacancy_age_days == 7
    assert settings.backend_url == "http://localhost:8080/api/v1"
    assert settings.parser_api_key == "test_parser_secret_key"
    assert settings.poll_interval_seconds == 1800
    assert settings.request_delay_seconds == 1.0
    assert settings.request_timeout == 30
    assert settings.batch_size == 50
    assert settings.sqlite_db_path == "data/state.sqlite"
    assert settings.log_level == "INFO"


def test_custom_settings_from_env(monkeypatch):
    monkeypatch.setenv("WEB3CAREER_BASE_URL", "https://custom.web3.career")
    monkeypatch.setenv("WEB3CAREER_MAX_PAGES", "10")
    monkeypatch.setenv("WEB3CAREER_MAX_VACANCY_AGE_DAYS", "14")
    monkeypatch.setenv("REQUEST_DELAY_SECONDS", "2.5")
    monkeypatch.setenv("PARSER_API_KEY", "custom_secret")

    settings = Settings()
    assert settings.web3career_base_url == "https://custom.web3.career"
    assert settings.web3career_max_pages == 10
    assert settings.web3career_max_vacancy_age_days == 14
    assert settings.request_delay_seconds == 2.5
    assert settings.parser_api_key == "custom_secret"
