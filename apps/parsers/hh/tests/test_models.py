from datetime import UTC, datetime

from models import CreateVacancyRequest, LocationDTO, SalaryDTO


def test_create_vacancy_payload_matches_current_contract_model():
    vacancy = CreateVacancyRequest(
        external_id="101",
        source="hh",
        title="Senior Python Developer",
        company="Example",
        salary=SalaryDTO(
            text="от 150 000 ₽",
            from_=150000,
            to=200000,
            currency="RUB",
            gross=True,
        ),
        grade="senior",
        employment_types=["remote"],
        location=LocationDTO(text="Москва", country="RU", city="Москва"),
        description="A useful description that is long enough for the backend contract. " * 6,
        url="https://hh.ru/vacancy/101",
        published_at=datetime(2026, 12, 16, 8, tzinfo=UTC),
        parsed_at=datetime(2026, 12, 16, 9, tzinfo=UTC),
        raw_text="internal source text",
    )

    payload = vacancy.to_payload_dict()

    assert payload["grade"] == "SENIOR"
    assert payload["employment_types"] == ["REMOTE"]
    assert payload["salary"] == {
        "text": "от 150 000 ₽",
        "from": 150000,
        "to": 200000,
        "currency": "RUB",
    }
    assert payload["location"] == {"text": "Москва", "country": "RU", "city": "Москва"}
    assert "gross" not in payload["salary"]
    assert "raw_text" not in payload

