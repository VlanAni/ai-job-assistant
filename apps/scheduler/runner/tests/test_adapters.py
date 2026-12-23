import pytest

from kiko_runner.adapters import PARSER_NAMES, InvalidParams, parser_arguments


def test_supported_parsers_and_default_commands():
    expected = {
        "vk": ("-m", "vk_parser", "scheduler"),
        "habr": ("-m", "habr_parser", "scheduler"),
        "yandex": ("-m", "yandex_parser", "scheduler"),
        "telegram": ("-m", "src", "--mode", "scheduler"),
        "hirify": ("-m", "src", "--mode", "scheduler"),
        "web3career": ("-m", "src", "--mode", "scheduler"),
    }
    assert set(PARSER_NAMES) == set(expected)
    assert {parser: parser_arguments(parser, {}) for parser in PARSER_NAMES} == expected


@pytest.mark.parametrize(
    ("parser", "params", "args"),
    [
        ("vk", {"city": 1}, ("vk_parser", "dev", "--city=1")),
        ("habr", {}, ("habr_parser", "dev")),
        ("yandex", {}, ("yandex_parser", "dev")),
        ("telegram", {}, ("src", "--mode", "dev", "--run-once")),
        (
            "hirify",
            {"max_pages": 2},
            ("src", "--mode", "dev", "--run-once", "--max-pages=2"),
        ),
        (
            "web3career",
            {"max_pages": 2},
            ("src", "--mode", "dev", "--run-once", "--max-pages=2"),
        ),
    ],
)
def test_dev_arguments(parser, params, args):
    assert parser_arguments(parser, params, mode="dev") == ("-m", *args)


def test_dev_output_cannot_be_overridden():
    with pytest.raises(InvalidParams, match="unsupported parameter"):
        parser_arguments("vk", {"output": "/tmp/preview.json"}, mode="dev")


@pytest.mark.parametrize(
    ("parser", "params", "expected"),
    [
        (
            "vk",
            {
                "city": ["Москва", 12],
                "specialty": 17,
                "area": "Разработка",
                "group": "Platform",
                "tag": "Backend",
                "batch_size": 30,
            },
            (
                "--city=Москва",
                "--city=12",
                "--specialty=17",
                "--area=Разработка",
                "--group=Platform",
                "--tag=Backend",
                "--batch-size=30",
            ),
        ),
        (
            "habr",
            {
                "specialty": "Frontend",
                "skill": ["Django", "Python"],
                "location": "Москва",
                "qualification": 4,
                "employment_type": "part_time",
                "remote": True,
                "has_accreditation": False,
                "batch_size": 25,
                "max_new": 2,
            },
            (
                "--specialty=Frontend",
                "--skill=Django",
                "--skill=Python",
                "--location=Москва",
                "--qualification=4",
                "--employment-type=part_time",
                "--remote",
                "--batch-size=25",
                "--max-new=2",
            ),
        ),
        (
            "yandex",
            {
                "city": "Москва",
                "country": "Россия",
                "profession": "Разработчик",
                "skill": "Go",
                "team": "Облако",
                "level": "Junior",
                "work_mode": ["remote", "mixed"],
                "employment_type": "intern",
                "text": "-full stack",
                "fast_track": True,
                "max_new": 1,
                "batch_size": 10,
            },
            (
                "--city=Москва",
                "--country=Россия",
                "--profession=Разработчик",
                "--skill=Go",
                "--team=Облако",
                "--level=Junior",
                "--work-mode=remote",
                "--work-mode=mixed",
                "--employment-type=intern",
                "--text=-full stack",
                "--fast-track",
                "--max-new=1",
                "--batch-size=10",
            ),
        ),
        ("hirify", {"max_pages": 2}, ("--max-pages=2",)),
        ("web3career", {"max_pages": 2, "batch_size": 25}, ("--max-pages=2", "--batch-size=25")),
    ],
)
def test_scheduler_arguments(parser, params, expected):
    assert parser_arguments(parser, params) == (
        *parser_arguments(parser, {}),
        *expected,
    )


@pytest.mark.parametrize(
    ("parser", "params", "expected"),
    [
        ("invalid", {}, "unknown parser"),
        ("vk", {"--batch-size": 10}, "unsupported parameter"),
        ("vk", {"output": "/tmp/preview.json"}, "unsupported parameter"),
        ("telegram", {"channels": ["dev"]}, "unsupported parameter"),
        ("telegram", {"login": True}, "unsupported parameter"),
        ("vk", {"city": []}, "at least one value"),
        ("vk", {"city": ["Moscow", None]}, "non-empty string"),
        ("vk", {"city": [["Moscow"]]}, "non-empty string"),
        ("vk", {"city": [True]}, "non-empty string"),
        ("vk", {"city": "   "}, "non-empty string"),
        ("habr", {"qualification": ["Junior", "Senior"]}, "non-empty string"),
        ("habr", {"has_accreditation": "false"}, "must be a boolean"),
        ("yandex", {"text": "java\0python"}, "without NUL characters"),
        ("yandex", {"text": 10}, "non-empty string"),
        ("hirify", {"max_pages": 0}, "positive integer"),
        ("hirify", {"max_pages": -1}, "positive integer"),
        ("hirify", {"max_pages": True}, "positive integer"),
        ("hirify", {"max_pages": 1.5}, "positive integer"),
        ("hirify", {"max_pages": "1"}, "positive integer"),
        ("web3career", {"max_pages": 0}, "positive integer"),
        ("web3career", {"batch_size": 0}, "positive integer"),
    ],
)
def test_rejects_invalid_scheduler_arguments(parser, params, expected):
    with pytest.raises(InvalidParams, match=expected):
        parser_arguments(parser, params)


@pytest.mark.parametrize("parser", ["vk", "habr", "yandex"])
@pytest.mark.parametrize("key", ["max_seconds", "max_new"])
def test_pass_limits_are_positive_integers(parser, key):
    for value in (0, -1, True, None, "1", 1.5):
        with pytest.raises(InvalidParams, match="positive integer"):
            parser_arguments(parser, {key: value})

@pytest.mark.parametrize("parser", ["vk", "habr", "yandex"])
def test_new_limit_cli_and_removed_page_limit(parser):
    assert parser_arguments(parser, {"max_new": 3})[-1] == "--max-new=3"
    with pytest.raises(InvalidParams, match="unsupported parameter"):
        parser_arguments(parser, {"max_pages": 1})
