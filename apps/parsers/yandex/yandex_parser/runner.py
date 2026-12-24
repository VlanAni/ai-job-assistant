import asyncio
import json
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta

import httpx

from .source import FIELDS, filter_params
from .vacancy import IncompleteVacancy, vacancy


async def collect(args, source, *, delivery=None, stream=None):
    counts = Counter()
    pending = []

    async def flush():
        nonlocal pending
        if pending:
            # An interrupted POST may already have been accepted by the backend.
            batch, pending = pending, []
            await delivery.send(batch)
            counts["acknowledged"] += len(batch)

    budget = asyncio.timeout(args.max_seconds)
    try:
        async with budget:
            async for item in vacancies(args, source, delivery, counts):
                counts["new"] += 1
                if delivery is None:
                    print(json.dumps(item, ensure_ascii=False), file=stream, flush=True)
                    counts["previewed"] += 1
                else:
                    pending.append(item)
                    if len(pending) == args.batch_size:
                        await flush()
                if args.max_new is not None and counts["new"] >= args.max_new:
                    break
            await flush()
    except TimeoutError:
        if not budget.expired():
            raise
        print("max_seconds reached, returning partial results", file=sys.stderr)
        async with asyncio.timeout(10):
            await flush()
        return 124
    print(json.dumps({"listed": 0} | counts), file=sys.stderr)
    return 0


async def vacancies(args, source, delivery, counts):
    selected = {field: getattr(args, field) for field in FIELDS.values()}
    params = filter_params(await source.catalog(), selected) if any(selected.values()) else []
    if args.text:
        params.append(("text", args.text))
    if args.fast_track:
        params.append(("is_fast_track", "true"))
    ids = set()
    async for row in source.listings(params):
        counts["listed"] += 1
        if type(row["id"]) is not int or row["id"] <= 0:
            raise ValueError("Missing numeric publication id")
        identifier = str(row["id"])
        if identifier in ids:
            counts["duplicate"] += 1
            continue
        ids.add(identifier)
        if delivery and delivery.contains(identifier):
            counts["already_delivered"] += 1
            continue
        if row.get("redirect_url"):
            counts["external"] += 1
            continue
        try:
            url, html = await source.detail(row)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (404, 410):
                raise
            counts["withdrawn"] += 1
            continue
        now = datetime.now(UTC)
        try:
            item = vacancy(row, url, html, now)
        except IncompleteVacancy as exc:
            print(f"Skipping {identifier}: {exc}", file=sys.stderr)
            counts["incomplete"] += 1
            continue
        if delivery is not None and datetime.fromisoformat(item["published_at"]) < now - timedelta(days=7):
            counts["stale"] += 1
            continue
        yield item
