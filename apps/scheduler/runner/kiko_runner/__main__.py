import argparse
import os
import sys
from pathlib import Path

import uvicorn

from .adapters import PARSER_NAMES
from .process import ProcessExecutor
from .service import create_app


def main(argv: list[str] | None = None) -> None:
    cli = argparse.ArgumentParser(
        description="Serve a Kiko parser's scheduler endpoint"
    )
    cli.add_argument(
        "parser",
        nargs="?",
        choices=PARSER_NAMES,
        default=os.getenv("KIKO_RUNNER_PARSER"),
        help="parser to run (defaults to KIKO_RUNNER_PARSER)",
    )
    cli.add_argument("--parser-root", type=Path, required=True)
    cli.add_argument("--parser-python", type=Path, default=Path(sys.executable))
    cli.add_argument("--host", default="127.0.0.1")
    cli.add_argument("--port", type=int, default=8000)
    cli.add_argument("--timeout-seconds", type=int, default=1800)
    args = cli.parse_args(argv)
    if args.parser is None:
        cli.error("a parser argument or KIKO_RUNNER_PARSER is required")

    parser_root = args.parser_root.expanduser().resolve()
    python = args.parser_python.expanduser().absolute()
    if not parser_root.is_dir():
        cli.error("--parser-root must be an existing directory")
    if not python.is_file():
        cli.error("--parser-python must be an existing executable")
    if args.timeout_seconds < 1:
        cli.error("--timeout-seconds must be positive")

    execute = ProcessExecutor(parser_root, python, args.timeout_seconds)
    uvicorn.run(
        create_app(args.parser, execute, timeout_seconds=args.timeout_seconds),
        host=args.host, port=args.port, workers=1
    )


if __name__ == "__main__":
    main()
