from datetime import UTC, datetime
from pathlib import Path

import pytest


@pytest.fixture
def fixtures_dir() -> Path:
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_listing_html(fixtures_dir: Path) -> str:
    return (fixtures_dir / "sample_listing.html").read_text(encoding="utf-8")


@pytest.fixture
def sample_job_html(fixtures_dir: Path) -> str:
    html = (fixtures_dir / "sample_job.html").read_text(encoding="utf-8")
    published_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return html.replace("{{PUBLISHED_AT}}", published_at)


@pytest.fixture
def sample_html_only_job(fixtures_dir: Path) -> str:
    return (fixtures_dir / "sample_html_only_job.html").read_text(encoding="utf-8")
