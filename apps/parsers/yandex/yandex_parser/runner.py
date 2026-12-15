import json
import sys
from collections import Counter
from datetime import UTC, datetime, timedelta

import httpx

from .source import FIELDS, filter_params
from .vacancy import IncompleteVacancy, vacancy


def collect(args, source, *, delivery=None, stream=None):
    selected = {field: getattr(args, field) for field in FIELDS.values()}
    params = filter_params(source.catalog(), selected) if any(selected.values()) else []
    if args.text:
        params.append(("text", args.text))
    if args.fast_track:
        params.append(("is_fast_track", "true"))
    ids = set()
    batch = []
    counts = Counter()
    for row in source.listings(params, args.max_pages):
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
            url, html = source.detail(row)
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
        if delivery is None:
            print(json.dumps(item, ensure_ascii=False), file=stream, flush=True)
            counts["previewed"] += 1
        elif datetime.fromisoformat(item["published_at"]) < now - timedelta(days=7):
            counts["stale"] += 1
        else:
            batch.append(item)
            if len(batch) == args.batch_size:
                delivery.send(batch)
                counts["acknowledged"] += len(batch)
                batch.clear()
    if batch:
        delivery.send(batch)
        counts["acknowledged"] += len(batch)
    print(json.dumps(dict(listed=0) | counts), file=sys.stderr)
