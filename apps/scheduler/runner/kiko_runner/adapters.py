from collections.abc import Callable
from typing import Any

from .models import RunMode


class InvalidParams(ValueError):
    pass


def _text(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise InvalidParams(f"{name} must be a non-empty string without NUL characters")
    return value


def _filter_value(name: str, value: Any) -> str:
    if type(value) is int:
        return str(value)
    return _text(name, value)


def _text_option(name: str, flag: str, value: Any) -> tuple[str, ...]:
    return (f"{flag}={_text(name, value)}",)


def _filter_option(name: str, flag: str, value: Any) -> tuple[str, ...]:
    return (f"{flag}={_filter_value(name, value)}",)


def _repeatable_option(name: str, flag: str, value: Any) -> tuple[str, ...]:
    values = value if isinstance(value, list) else [value]
    if not values:
        raise InvalidParams(f"{name} must have at least one value")
    return tuple(f"{flag}={_filter_value(name, item)}" for item in values)


def _positive_option(name: str, flag: str, value: Any) -> tuple[str, ...]:
    if type(value) is not int or value < 1:
        raise InvalidParams(f"{name} must be a positive integer")
    return (f"{flag}={value}",)


def _switch(name: str, flag: str, value: Any) -> tuple[str, ...]:
    if not isinstance(value, bool):
        raise InvalidParams(f"{name} must be a boolean")
    return (flag,) if value else ()


_Option = Callable[[str, str, Any], tuple[str, ...]]

_PARSERS: dict[str, tuple[str, dict[str, _Option]]] = {
    "vk": (
        "vk_parser",
        {
            "city": _repeatable_option,
            "specialty": _repeatable_option,
            "area": _repeatable_option,
            "group": _repeatable_option,
            "tag": _repeatable_option,
            "batch_size": _positive_option,
            "max_new": _positive_option,
            "max_seconds": _positive_option,
        },
    ),
    "habr": (
        "habr_parser",
        {
            "specialty": _repeatable_option,
            "skill": _repeatable_option,
            "location": _repeatable_option,
            "qualification": _filter_option,
            "employment_type": _text_option,
            "remote": _switch,
            "has_accreditation": _switch,
            "batch_size": _positive_option,
            "max_new": _positive_option,
            "max_seconds": _positive_option,
        },
    ),
    "yandex": (
        "yandex_parser",
        {
            "city": _repeatable_option,
            "country": _repeatable_option,
            "profession": _repeatable_option,
            "skill": _repeatable_option,
            "team": _repeatable_option,
            "level": _repeatable_option,
            "work_mode": _repeatable_option,
            "employment_type": _repeatable_option,
            "text": _text_option,
            "fast_track": _switch,
            "max_new": _positive_option,
            "max_seconds": _positive_option,
            "batch_size": _positive_option,
        },
    ),
    "telegram": ("src", {}),
    "hirify": ("src", {"max_pages": _positive_option}),
    "web3career": ("src", {"max_pages": _positive_option, "batch_size": _positive_option}),
}
PARSER_NAMES = tuple(_PARSERS)


def parser_arguments(
    parser: str, params: dict[str, Any], *, mode: RunMode = "scheduler"
) -> tuple[str, ...]:
    if parser not in _PARSERS:
        raise InvalidParams(f"unknown parser: {parser}")
    if mode not in ("scheduler", "dev"):
        raise InvalidParams(f"unsupported run mode: {mode}")
    module, supported = _PARSERS[parser]
    arguments = ["-m", module]
    if parser in ("telegram", "hirify", "web3career"):
        arguments.extend(("--mode", mode))
        if mode == "dev":
            arguments.append("--run-once")
    else:
        arguments.append(mode)
    for name, value in params.items():
        option = supported.get(name)
        if option is None:
            raise InvalidParams(f"unsupported parameter for {parser}: {name}")
        flag = f"--{name.replace('_', '-')}"
        arguments.extend(option(name, flag, value))
    return tuple(arguments)
