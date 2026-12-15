# ruff: noqa: E501
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from src.__main__ import main
from src.extractor.web3career_extractor import Web3CareerExtractor

LISTING_HTML = """
<!DOCTYPE html>
<html>
<body>
<table>
  <tbody>
    <tr class="table_row">
      <td><a href="/senior-smart-contract-engineer-ether-fi/156110">Senior Smart Contract Engineer</a></td>
      <td><span>ether.fi</span></td>
      <td><time>6d</time></td>
    </tr>
  </tbody>
</table>
</body>
</html>
"""

DETAIL_HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<script type="application/ld+json">
{{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "Senior Smart Contract Engineer",
  "datePosted": "{date_posted}",
  "description": "About us: ether.fi is looking for a Senior Smart Contract Engineer to scale our DeFi protocol. Responsibilities include designing smart contracts, auditing Solidity code, and collaborating with cross-functional teams on protocol upgrades. We offer competitive compensation, token options, and flexible remote culture with unlimited vacation.",
  "employmentType": "Full-time",
  "hiringOrganization": {{"@type": "Organization", "name": "ether.fi"}},
  "jobLocation": {{"@type": "Place", "address": {{"@type": "PostalAddress", "addressCountry": "United States", "addressLocality": "Denver", "addressRegion": "CO"}}}},
  "baseSalary": {{"@type": "MonetaryAmount", "currency": "USD", "value": {{"@type": "QuantitativeValue", "minValue": 120000, "maxValue": 230000, "unitText": "YEAR"}}}}
}}
</script>
</head>
<body><h1>Fallback</h1></body>
</html>
"""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mode", "failed", "inserted", "ignored"),
    [
        ("scheduler", False, 0, 0),
        ("scheduler", True, 2, 1),
        ("dev", False, 0, 0),
    ],
)
async def test_main_reports_scheduler_counts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    failed: bool,
    inserted: int,
    ignored: int,
) -> None:
    result_path = tmp_path / "result.json"
    monkeypatch.setattr(sys, "argv", ["prog", "--mode", mode])
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(result_path))
    monkeypatch.setenv("SQLITE_DB_PATH", str(tmp_path / "state.sqlite"))
    sink = SimpleNamespace(
        confirmed_inserted=inserted, confirmed_ignored=ignored, close=AsyncMock()
    )
    orchestrator = SimpleNamespace(
        run_once=AsyncMock(side_effect=RuntimeError("extraction failed") if failed else None)
    )
    scheduler = SimpleNamespace(start=AsyncMock(), stop=AsyncMock())
    with (
        patch("src.__main__.BackendApiSink", return_value=sink),
        patch("src.__main__.PipelineOrchestrator", return_value=orchestrator),
        patch("src.__main__.Scheduler", return_value=scheduler),
    ):
        if failed:
            with pytest.raises(SystemExit) as error:
                await main()
            assert error.value.code == 1
        else:
            await main()

    sink.close.assert_awaited_once()
    if mode == "scheduler":
        assert json.loads(result_path.read_text(encoding="utf-8")) == {
            "inserted": inserted,
            "ignored": ignored,
        }
    else:
        assert not result_path.exists()


@pytest.mark.asyncio
async def test_dev_preview_writes_jsonl_and_skips_backend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    result_path = tmp_path / "preview.jsonl"
    result_path.write_text("previous report\n", encoding="utf-8")
    state_path = tmp_path / "state.sqlite"
    state_path.write_bytes(b"previous scheduler state")
    monkeypatch.setattr(
        sys,
        "argv",
        ["prog", "--mode", "dev", "--run-once", "--output", str(result_path), "--max-pages", "1"],
    )
    monkeypatch.setenv("SQLITE_DB_PATH", str(state_path))
    monkeypatch.setenv("REQUEST_DELAY_SECONDS", "0")
    monkeypatch.setenv("BATCH_SIZE", "1")
    monkeypatch.setenv("KIKO_RUN_RESULT_FILE", str(tmp_path / "scheduler-result.json"))
    detail_html = DETAIL_HTML_TEMPLATE.format(
        date_posted=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S+00:00")
    )

    async def fetch(url: str, **kwargs):
        class Response:
            status = 200
            headers = {}

            def __init__(self, body: str) -> None:
                self.body = body.encode("utf-8")

        if "/156110" in url and "table_row" not in url:
            return Response(detail_html)
        return Response(LISTING_HTML)

    fetcher = SimpleNamespace(get=AsyncMock(side_effect=fetch))
    with (
        patch(
            "src.__main__.Web3CareerExtractor",
            side_effect=lambda **kw: Web3CareerExtractor(**kw, fetcher=fetcher),
        ),
        patch("src.__main__.BackendApiSink") as backend,
    ):
        await main()

    lines = [
        line
        for line in result_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lines) == 1
    vacancy = json.loads(lines[0])
    assert vacancy["external_id"] == "156110"
    assert vacancy["source"] == "web3career"
    backend.assert_not_called()

    assert state_path.read_bytes() == b"previous scheduler state"
    assert not (tmp_path / "scheduler-result.json").exists()
