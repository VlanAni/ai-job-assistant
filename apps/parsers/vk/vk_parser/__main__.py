import argparse
import asyncio
import json
import os
import signal
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx

from .delivery_state import DeliveryState
from .parser import VKParser
from .sink import SinkError, VacancySink
from .source import FIELDS, ORIGIN, VKSource


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def options(argv=None):
    cli = argparse.ArgumentParser(description="Run one VK Careers collection pass")
    common = argparse.ArgumentParser(add_help=False)
    for flag, field in [("city", "town"), ("specialty", "specialty"), ("area", "prof_area"),
                        ("group", "group"), ("tag", "tags")]:
        common.add_argument(f"--{flag}", dest=field, action="append", metavar="NAME_OR_ID")
    common.add_argument("--batch-size", type=positive)
    common.add_argument("--max-seconds", type=positive, help="Time budget in seconds per pass")
    common.add_argument("--max-new", type=positive, help="Maximum new valid vacancies per pass")

    commands = cli.add_subparsers(dest="mode", required=True)
    commands.add_parser("scheduler", parents=[common], help="Deliver one run to the backend")
    periodic = commands.add_parser("periodic", parents=[common], help="Deliver repeatedly until stopped")
    periodic.add_argument("--interval-seconds", type=int,
                          default=os.getenv("VK_INTERVAL_SECONDS", "3600"),
                          help="Delay after each pass (default: VK_INTERVAL_SECONDS or 3600)")
    dev = commands.add_parser("dev", parents=[common], help="Inspect records locally")
    dev.add_argument("--output", metavar="FILE", default="-", help="UTF-8 output file (default: stdout)")
    dev.add_argument("--list-filters", action="store_true", help="Print the numeric filter catalog")
    dev.add_argument("--dry-run", action="store_true", help=argparse.SUPPRESS)

    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or (argv[0].startswith("-") and argv[0] not in ("-h", "--help")):
        mode = "dev" if "--dry-run" in argv or "--list-filters" in argv else "scheduler"
        argv.insert(0, mode)
    args = cli.parse_args(argv)
    if args.batch_size is None:
        args.batch_size = 1 if args.mode == "dev" else 50
    if args.mode == "periodic" and args.interval_seconds < 1:
        cli.error("--interval-seconds must be positive")
    if args.mode in ("scheduler", "periodic") and not all(os.getenv(k) for k in ("BACKEND_URL", "PARSER_API_KEY")):
        cli.error(f"{args.mode} requires BACKEND_URL and PARSER_API_KEY")
    return args


async def collect(args, source, sink, state=None):
    parser = VKParser(source, sink, args.batch_size, state=state)
    filters = {field: getattr(args, field) for field in FIELDS if getattr(args, field)}
    result_file = os.getenv("KIKO_RUN_RESULT_FILE") if args.mode == "scheduler" else None
    budget = asyncio.timeout(args.max_seconds)
    try:
        async with budget:
            stats = await parser.run(filters=filters, max_new=args.max_new)
    except TimeoutError:
        if not budget.expired():
            raise
        print("max_seconds reached, returning partial results", file=sys.stderr)
        async with asyncio.timeout(10):
            await parser.flush()
        return 124
    finally:
        if result_file:
            Path(result_file).write_text(
                json.dumps({"inserted": parser.stats.inserted, "ignored": parser.stats.ignored}),
                encoding="utf-8",
            )
    summary = dict(asdict(stats), stale=parser.stale, already_delivered=parser.already_delivered, dry_run=args.mode == "dev")
    print(json.dumps(summary), file=sys.stderr)
    return 3 if stats.invalid and not (stats.valid or parser.already_delivered) else 0


async def monitor(args, source, stream):
    if args.list_filters:
        async with asyncio.timeout(args.max_seconds):
            print(json.dumps(await source.catalog(), ensure_ascii=False, sort_keys=True), file=stream)
        return 0
    return await collect(args, source, VacancySink(preview=stream))


async def run(args):
    async with httpx.AsyncClient(base_url=ORIGIN, timeout=30,
                                 headers={"User-Agent": "Kiko-VK-Parser/0.1"}) as client:
        source = VKSource(client)
        if args.mode in ("periodic", "scheduler"):
            async with httpx.AsyncClient(
                base_url=os.environ["BACKEND_URL"].rstrip("/") + "/", timeout=30,
                headers={"X-Parser-Api-Key": os.environ["PARSER_API_KEY"]},
            ) as backend:
                path = os.getenv("PARSER_STATE_DB") or (
                    Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
                    / "kiko" / "vk.sqlite3"
                )
                with DeliveryState.open(path, os.environ["BACKEND_URL"], "vk") as state:
                    return await collect(args, source, VacancySink(client=backend), state)
        if args.output == "-":
            return await monitor(args, source, sys.stdout)

        target = Path(args.output)
        stream = NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False)
        temporary = Path(stream.name)
        try:
            with stream:
                status = await monitor(args, source, stream)
            if status == 0 or (status == 124 and temporary.stat().st_size):
                temporary.replace(target)
            return status
        finally:
            temporary.unlink(missing_ok=True)


async def run_once(args):
    try:
        return await run(args)
    except (httpx.HTTPError, sqlite3.Error, OSError, ValueError, KeyError, TypeError, SinkError) as exc:
        print(f"VK parser failed: {exc}", file=sys.stderr)
        return 1


async def run_periodically(args):
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, task.cancel)
    try:
        while True:
            code = await run_once(args)
            if code:
                print(f"VK pass exited with status {code}; retrying in {args.interval_seconds}s",
                      file=sys.stderr)
            await asyncio.sleep(args.interval_seconds)
    except asyncio.CancelledError:
        return 0
    finally:
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.remove_signal_handler(sig)


def main(argv=None):
    args = options(argv)
    if args.mode == "periodic":
        return asyncio.run(run_periodically(args))
    return asyncio.run(run_once(args))


if __name__ == "__main__":
    sys.exit(main())
