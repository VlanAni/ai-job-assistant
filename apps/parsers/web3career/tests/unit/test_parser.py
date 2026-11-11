from datetime import UTC, datetime

import pytest

from src.models.raw_job import RawWeb3Job
from src.transformer.job_parser import JobParser

SAMPLE_DETAIL_JSONLD_HTML = (
    "<!DOCTYPE html>\n<html>\n<head>\n"
    '<script type="application/ld+json">\n'
    "{\n"
    '  "@context": "https://schema.org",\n'
    '  "@type": "JobPosting",\n'
    '  "title": "Senior Smart Contract Engineer",\n'
    '  "datePosted": "2026-11-09T22:31:04+00:00",\n'
    '  "description": "About us: &lt;strong&gt;ether.fi&lt;/strong&gt; is looking for a Senior '
    "Engineer to scale our DeFi protocol. Responsibilities include designing smart "
    "contracts, auditing Solidity code, and collaborating with cross-functional teams. "
    'We offer competitive compensation, token options, and flexible remote culture.",\n'
    '  "employmentType": "Full-time",\n'
    '  "hiringOrganization": {\n'
    '    "@type": "Organization",\n'
    '    "name": "ether.fi"\n'
    "  },\n"
    '  "jobLocation": {\n'
    '    "address": {\n'
    '      "addressCountry": "United States",\n'
    '      "addressLocality": "Denver",\n'
    '      "addressRegion": "CO"\n'
    "    }\n"
    "  },\n"
    '  "baseSalary": {\n'
    '    "@type": "MonetaryAmount",\n'
    '    "currency": "USD",\n'
    '    "value": {\n'
    '      "minValue": 120000.0,\n'
    '      "maxValue": 230000.0,\n'
    '      "unitText": "YEAR"\n'
    "    }\n"
    "  }\n"
    "}\n"
    "</script>\n"
    "</head>\n"
    "<body><h1>Fallback Title</h1></body>\n"
    "</html>\n"
)

SAMPLE_DETAIL_DOM_FALLBACK_HTML = """
<!DOCTYPE html>
<html>
<head><title>Web3 Career</title></head>
<body>
  <h1>Junior Frontend Developer</h1>
  <div class="company-name">Uniswap Labs</div>
  <div id="job-description">
    We are looking for a Junior Frontend Developer to build modern decentralized applications.
    You will work with React, Next.js, ethers.js, and wagmi to craft high-performance interfaces.
    This is a hybrid position based in New York. We provide comprehensive health insurance,
    flexible working hours, continuous mentorship, and cutting-edge equipment.
  </div>
</body>
</html>
"""


@pytest.mark.asyncio
async def test_transform_with_json_ld():
    parser = JobParser()
    raw = RawWeb3Job(
        job_id="156110",
        url="https://web3.career/senior-smart-contract-engineer-ether-fi/156110",
        html=SAMPLE_DETAIL_JSONLD_HTML,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is not None
    assert vacancy.external_id == "156110"
    assert vacancy.source == "web3career"
    assert vacancy.title == "Senior Smart Contract Engineer"
    assert vacancy.company == "ether.fi"
    assert vacancy.grade == "senior"
    assert vacancy.salary is not None
    assert vacancy.salary.from_ == 120000
    assert vacancy.salary.to == 230000
    assert vacancy.salary.currency == "USD"
    assert vacancy.location is not None
    assert vacancy.location.country == "United States"
    assert vacancy.location.city == "Denver"
    assert len(vacancy.description) >= 300
    assert "ether.fi" in vacancy.description
    assert "<strong" not in vacancy.description


@pytest.mark.asyncio
async def test_transform_with_dom_fallback():
    parser = JobParser()
    raw = RawWeb3Job(
        job_id="200001",
        url="https://web3.career/junior-frontend-developer/200001",
        html=SAMPLE_DETAIL_DOM_FALLBACK_HTML,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is not None
    assert vacancy.external_id == "200001"
    assert vacancy.title == "Junior Frontend Developer"
    assert vacancy.company == "Uniswap Labs"
    assert vacancy.grade == "junior"
    assert "hybrid" in vacancy.employment_types
    assert len(vacancy.description) >= 300


@pytest.mark.asyncio
async def test_transform_short_title_returns_none():
    parser = JobParser()
    raw = RawWeb3Job(
        job_id="200002",
        url="https://web3.career/job/200002",
        html="<html><body><h1>Go</h1><div>Some text</div></body></html>",
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is None


@pytest.mark.asyncio
async def test_transform_empty_description_returns_none():
    parser = JobParser()
    raw = RawWeb3Job(
        job_id="200003",
        url="https://web3.career/job/200003",
        html="<html><body><h1>Valid Job Title</h1><div id='job-description'></div></body></html>",
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is None


@pytest.mark.asyncio
async def test_transform_long_description_truncation():
    parser = JobParser()
    long_desc = "A" * 3000
    html = f"""
    <html>
    <head>
    <script type="application/ld+json">
    {{
      "@type": "JobPosting",
      "title": "Lead Blockchain Architect",
      "description": "{long_desc}"
    }}
    </script>
    </head>
    <body></body>
    </html>
    """
    raw = RawWeb3Job(
        job_id="200004",
        url="https://web3.career/job/200004",
        html=html,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is not None
    assert len(vacancy.description) <= 2500
    assert vacancy.description.endswith("...")
    assert vacancy.grade == "lead"


@pytest.mark.asyncio
async def test_transform_salary_variations():
    parser = JobParser()
    html_flat = """
    <html>
    <head>
    <script type="application/ld+json">
    {
      "@type": "JobPosting",
      "title": "Intern Protocol Analyst",
      "description": "Analysis of AMM protocols and on-chain liquidity dynamics.",
      "baseSalary": {
        "value": 60000,
        "currency": "EUR"
      }
    }
    </script>
    </head>
    <body></body>
    </html>
    """
    raw = RawWeb3Job(
        job_id="200005",
        url="https://web3.career/job/200005",
        html=html_flat,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is not None
    assert vacancy.grade == "intern"
    assert vacancy.salary is not None
    assert vacancy.salary.from_ == 60000
    assert vacancy.salary.to == 60000
    assert vacancy.salary.currency == "EUR"


@pytest.mark.asyncio
async def test_transform_graph_json_ld():
    parser = JobParser()
    html_graph = """
    <html>
    <head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@graph": [
        {
          "@type": "Organization",
          "name": "Polygon Labs"
        },
        {
          "@type": "JobPosting",
          "title": "Middle Rust Infrastructure Engineer",
          "description": "Build high-throughput ZK rollups and infrastructure in Rust and C++.",
          "employmentType": "Contract"
        }
      ]
    }
    </script>
    </head>
    <body></body>
    </html>
    """
    raw = RawWeb3Job(
        job_id="200006",
        url="https://web3.career/job/200006",
        html=html_graph,
        fetched_at=datetime.now(UTC),
    )
    vacancy = await parser.transform(raw)
    assert vacancy is not None
    assert vacancy.title == "Middle Rust Infrastructure Engineer"
    assert vacancy.grade == "middle"
    assert "contract" in vacancy.employment_types
