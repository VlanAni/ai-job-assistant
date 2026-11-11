from src.models.raw_job import RawWeb3Job
from src.models.vacancy import (
    BatchCreateVacanciesRequest,
    BatchCreateVacanciesResponse,
    BatchIngestVacanciesResponse,
    CreateVacancyRequest,
    LocationDTO,
    SalaryDTO,
)

__all__ = [
    "RawWeb3Job",
    "SalaryDTO",
    "LocationDTO",
    "CreateVacancyRequest",
    "BatchCreateVacanciesRequest",
    "BatchCreateVacanciesResponse",
    "BatchIngestVacanciesResponse",
]
