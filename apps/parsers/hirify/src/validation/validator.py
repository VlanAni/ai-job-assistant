from parsers_base.validation.validator import (
    VacancyValidator as BaseVacancyValidator,
)
from parsers_base.validation.validator import (
    ValidationResult,
)

from src.validation.rules import HIRIFY_ALLOWED_SOURCES


class VacancyValidator(BaseVacancyValidator):
    def __init__(self, allowed_sources: set[str] | None = None) -> None:
        sources = allowed_sources if allowed_sources is not None else HIRIFY_ALLOWED_SOURCES
        super().__init__(allowed_sources=sources)


__all__ = [
    "VacancyValidator",
    "ValidationResult",
]
