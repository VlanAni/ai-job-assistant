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
from .filters import EMPLOYMENT, GRADES, build_query
from .parser import HabrParser
from .sink import SinkError, VacancySink
from .site import ORIGIN, HabrSite


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def options(argv=None):
    cli = argparse.ArgumentParser(description="Collect vacancies from Habr Career")
    modes = cli.add_subparsers(dest="mode", required=True)
    common = argparse.ArgumentParser(add_help=False)
    for flag in ("specialty", "skill", "location"):
        common.add_argument(f"--{flag}", action="append", default=[], metavar="NAME_OR_CODE",
                            help="Repeat for multiple values")
    common.add_argument("--qualification", "--qid", action="append", metavar="NAME_OR_ID")
    common.add_argument("--employment-type", default="any", metavar="TYPE")
    common.add_argument("--remote", action="store_true")
    common.add_argument("--has-accreditation", action="store_true")
    common.add_argument("--batch-size", type=positive)
    common.add_argument("--max-seconds", type=positive, help="Time budget in seconds per pass")
    common.add_argument("--max-new", type=positive, help="Maximum new valid vacancies per pass")
    dev = modes.add_parser("dev", parents=[common], help="Write one pass to stdout or a file")
    dev.add_argument("--output", default="-", metavar="FILE")
    dev.add_argument("--list-filters", action="store_true",
                     help="Show specialties and grades. Use --skill / --location for suggestions")
    modes.add_parser("scheduler", parents=[common], help="Send one pass to the backend")
    periodic = modes.add_parser("periodic", parents=[common], help="Repeat until stopped")
    periodic.add_argument("--interval-seconds", type=positive,
                          default=os.getenv("HABR_INTERVAL_SECONDS", "3600"))
    args = cli.parse_args(argv)
    if args.qualification and len(args.qualification) > 1:
        cli.error("Habr accepts one --qualification per search")
    args.qualification = args.qualification[0] if args.qualification else None
    if args.qualification is not None and not args.qualification.strip():
        cli.error("--qualification requires a name or ID")
    args.batch_size = args.batch_size or (1 if args.mode == "dev" else 50)
    if args.mode != "dev" and not all(os.getenv(k) for k in ("BACKEND_URL", "PARSER_API_KEY")):
        cli.error(f"{args.mode} requires BACKEND_URL and PARSER_API_KEY")
    return args


async def collect(args, site, sink, state=None):
    parser = HabrParser(site, sink, args.batch_size, state=state)
    result_file = os.getenv("KIKO_RUN_RESULT_FILE") if args.mode == "scheduler" else None
    budget = asyncio.timeout(args.max_seconds)
    try:
        async with budget:
            query = await build_query(site, args)
            stats = await parser.run(query=query, max_new=args.max_new)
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
    print(json.dumps({**asdict(stats), "skipped": dict(parser.skipped)}), file=sys.stderr)
    if (not stats.valid and not parser.skipped["already_delivered"]
            and (stats.invalid or parser.skipped["missing_grade"] or parser.skipped["missing_work_format"])):
        return 3
    return 0


async def preview(args, site, stream):
    if args.list_filters:
        async with asyncio.timeout(args.max_seconds):
            catalog = {"specialties": await site.specialties(), "qualifications": GRADES,
                       "employment_types": EMPLOYMENT}
            for field, terms in (("skills", args.skill), ("locations", args.location)):
                catalog[field] = {term: await site.suggestions(field, term) for term in terms}
            print(json.dumps(catalog, ensure_ascii=False), file=stream)
        return 0
    return await collect(args, site, VacancySink(preview=stream))


async def run(args):
    async with httpx.AsyncClient(base_url=ORIGIN, timeout=30,
                                 headers={"User-Agent": "Kiko-Habr-Parser/0.1"}) as client:
        site = HabrSite(client)
        if args.mode != "dev":
            async with httpx.AsyncClient(base_url=os.environ["BACKEND_URL"].rstrip("/") + "/",
                                         headers={"X-Parser-Api-Key": os.environ["PARSER_API_KEY"]},
                                         timeout=30) as backend:
                path = os.getenv("PARSER_STATE_DB") or (
                    Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
                    / "kiko" / "habr.sqlite3"
                )
                with DeliveryState.open(path, os.environ["BACKEND_URL"], "habr") as state:
                    return await collect(args, site, VacancySink(client=backend), state)
        if args.output == "-":
            return await preview(args, site, sys.stdout)
        target = Path(args.output)
        stream = NamedTemporaryFile(dir=target.parent, mode="w", encoding="utf-8", delete=False)
        temporary = Path(stream.name)
        try:
            with stream:
                status = await preview(args, site, stream)
            if status == 0 or (status == 124 and temporary.stat().st_size):
                temporary.replace(target)
            return status
        finally:
            temporary.unlink(missing_ok=True)


async def once(args):
    try:
        return await run(args)
    except (httpx.HTTPError, SinkError, sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Habr parser failed: {exc}", file=sys.stderr)
        return 1


async def periodically(args):
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    installed = []
    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, task.cancel)
                installed.append(sig)
            except NotImplementedError:
                break
        while True:
            status = await once(args)
            if status:
                print(f"Habr pass exited with status {status}", file=sys.stderr)
            await asyncio.sleep(args.interval_seconds)
    except asyncio.CancelledError:
        return 0
    finally:
        for sig in installed:
            loop.remove_signal_handler(sig)


def main(argv=None):
    args = options(argv)
    try:
        return asyncio.run(periodically(args) if args.mode == "periodic" else once(args))
    except KeyboardInterrupt:
        return 130
