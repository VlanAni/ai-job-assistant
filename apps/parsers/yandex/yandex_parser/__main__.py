import argparse
import json
import os
import signal
import sqlite3
import sys
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx

from .delivery import Delivery
from .runner import collect
from .source import FIELDS, ORIGIN, Source


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def options(argv=None):
    cli = argparse.ArgumentParser(description="Collect vacancies from Yandex Jobs")
    common = argparse.ArgumentParser(add_help=False)
    for flag, field in FIELDS.items():
        common.add_argument(f"--{flag}", dest=field, action="append", metavar="LABEL_OR_CODE")
    common.add_argument("--text", help="Full-text query")
    common.add_argument("--fast-track", action="store_true")
    common.add_argument("--max-pages", type=positive, help="Stop after this many listing pages")
    commands = cli.add_subparsers(dest="mode", required=True)
    dev = commands.add_parser("dev", parents=[common], help="Preview one pass as JSON Lines")
    dev.add_argument("--output", default="-", help="UTF-8 output file, or - for stdout")
    dev.add_argument("--list-filters", action="store_true", help="Show current filter codes and labels")
    scheduled = argparse.ArgumentParser(parents=[common], add_help=False)
    scheduled.add_argument("--batch-size", type=positive, default=50)
    commands.add_parser("scheduler", aliases=["sheduler"], parents=[scheduled], help="Deliver one pass to the backend")
    periodic = commands.add_parser("periodic", parents=[scheduled], help="Repeat delivery passes")
    periodic.add_argument("--interval-seconds", type=positive, default=os.getenv("YANDEX_INTERVAL_SECONDS", "3600"))
    args = cli.parse_args(argv)
    if args.mode != "dev" and not all(os.getenv(k) for k in ("BACKEND_URL", "PARSER_API_KEY")):
        cli.error(f"{args.mode} requires BACKEND_URL and PARSER_API_KEY")
    return args


def preview(args, source, stream):
    if args.list_filters:
        print(json.dumps(source.catalog(), ensure_ascii=False, indent=2), file=stream)
    else:
        collect(args, source, stream=stream)


def run_once(args):
    with httpx.Client(base_url=ORIGIN, timeout=30, headers={"User-Agent": "Kiko-Yandex-Parser/0.1"}) as client:
        source = Source(client)
        if args.mode != "dev":
            state_home = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
            path = os.getenv("PARSER_STATE_DB") or state_home / "kiko/yandex.sqlite3"
            with httpx.Client(base_url=os.environ["BACKEND_URL"].rstrip("/") + "/", timeout=30,
                              headers={"X-Parser-Api-Key": os.environ["PARSER_API_KEY"]}) as backend:
                with Delivery.open(backend, path) as delivery:
                    result_file = os.getenv("KIKO_RUN_RESULT_FILE") if args.mode in ("scheduler", "sheduler") else None
                    try:
                        collect(args, source, delivery=delivery)
                    finally:
                        if result_file:
                            Path(result_file).write_text(
                                json.dumps({"inserted": delivery.inserted, "ignored": delivery.ignored}),
                                encoding="utf-8",
                            )
        elif args.output == "-":
            preview(args, source, sys.stdout)
        else:
            target = Path(args.output)
            temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False)
            path = Path(temp.name)
            try:
                with temp:
                    preview(args, source, temp)
                path.replace(target)
            finally:
                path.unlink(missing_ok=True)


def main(argv=None):
    args = options(argv)
    while True:
        try:
            run_once(args)
        except (httpx.HTTPError, OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
            print(f"Yandex parser failed: {exc}", file=sys.stderr)
            if args.mode != "periodic":
                return 1
        if args.mode != "periodic":
            return 0
        time.sleep(args.interval_seconds)


def stop(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
