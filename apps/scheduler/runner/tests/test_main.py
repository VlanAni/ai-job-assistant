import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from kiko_runner import __main__ as cli


@pytest.mark.parametrize("arguments, selected", [([], "vk"), (["habr"], "habr")])
def test_main_accepts_image_selector_or_explicit_parser(tmp_path, monkeypatch, arguments, selected):
    monkeypatch.setenv("KIKO_RUNNER_PARSER", "vk")
    with patch.object(cli, "create_app") as create_app, patch.object(cli.uvicorn, "run") as serve:
        cli.main([*arguments, "--parser-root", str(tmp_path), "--host", "0.0.0.0"])

    parser, executor = create_app.call_args.args
    assert parser == selected
    assert executor.parser_root == tmp_path.resolve()
    assert executor.python == Path(sys.executable)
    serve.assert_called_once_with(create_app.return_value, host="0.0.0.0", port=8000, workers=1)


def test_main_requires_a_parser_without_image_selector(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("KIKO_RUNNER_PARSER", raising=False)
    with pytest.raises(SystemExit) as exc:
        cli.main(["--parser-root", str(tmp_path)])
    assert exc.value.code == 2
    assert "a parser argument or KIKO_RUNNER_PARSER is required" in capsys.readouterr().err
