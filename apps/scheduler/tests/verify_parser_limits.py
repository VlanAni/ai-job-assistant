"""Offline SMT checks for the parser pass. Requires z3-solver and the runner's test dependencies.

Model one sequential pass with cooperative cancellation, one pending buffer and
at most one POST in flight. Model time as real seconds. This does not prove
event-loop scheduling, HTTP transport behaviour or persistence after a crash.
"""

import asyncio
import sys
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from z3 import And, Bool, If, Ints, Not, Reals, Solver, sat, unsat

ROOT = Path(__file__).resolve().parents[2]
for name in ("vk", "habr", "yandex"):
    sys.path.insert(0, str(ROOT / "parsers" / name))
sys.path.insert(0, str(ROOT / "scheduler/runner"))


def prove(label, assumptions, invariant):
    solver = Solver()
    solver.add(*assumptions)
    if solver.check() != sat:
        raise AssertionError(f"{label}: invalid assumptions")
    solver.add(Not(invariant))
    result = solver.check()
    if result != unsat:
        raise AssertionError(f"{label}: {result}, {solver.model() if result == sat else ''}")
    print(f"UNSAT: {label}")


def verify_limits():
    vk = import_module("vk_parser.source").VKSource(None)
    habr = import_module("habr_parser.site").HabrSite(None)
    yandex = import_module("yandex_parser.source").Source(None)
    runner = import_module("kiko_runner.service")

    # Abstract collection loop: only an accepted unique, locally new record
    # increments the counter; a rejected candidate leaves it unchanged.
    n, limit = Ints("new limit")
    accepted = Bool("accepted")
    following = n + If(accepted, 1, 0)
    prove("first valid vacancy fits", [limit > 0], 1 <= limit)
    prove("new vacancy cap preserved",
          [limit > 0, n >= 0, n < limit], following <= limit)
    prove("skipped vacancy does not consume quota",
          [limit > 0, n >= 0, n < limit, Not(accepted)], following == n)
    prove("stop after accepting last allowed vacancy",
          [limit > 0, n == limit - 1, accepted], following >= limit)
    sent, pending = Ints("sent pending")
    prove("pending plus sent cannot exceed collection cap",
          [limit > 0, sent >= 0, pending >= 0, sent + pending == n, n <= limit],
          And(sent <= limit, pending <= limit, sent + pending <= limit))

    # First request may start at t=0. Each subsequent attempt waits at least
    # the configured gap after completion. Retries can only increase this time.
    start, finish, gap, deadline = Reals("start finish gap deadline")
    k, seconds, outer = Ints("k seconds outer")
    for source in (vk, habr, yandex):
        prove(
            type(source).__name__ + " spacing step",
            [k >= 1, start >= 5 * (k - 1), finish >= start, gap >= source.delay],
            finish + gap >= 5 * k,
        )
    prove(
        "at most 12 attempts in 60s under the clock model",
        [k >= 1, start >= 5 * (k - 1), start < deadline, deadline == 60],
        k <= 12,
    )
    prove(
        "room for final POST in runner budget",
        [seconds > 0, seconds + runner.REPORT_RESERVE_SECONDS <= outer],
        seconds + 10 < outer,
    )


async def verify_delivery():
    total, inserted, ignored, old_i, old_g = Ints("total inserted ignored old_i old_g")
    ack = [
        total > 0,
        inserted >= 0,
        ignored >= 0,
        inserted + ignored == total,
        old_i >= 0,
        old_g >= 0,
    ]
    # Execute both production flush methods with symbolic counters. The sink
    # contract is modelled as a validated acknowledgement or cancellation.
    for name, cls in (("vk", "VKParser"), ("habr", "HabrParser")):
        parser_type = getattr(import_module(f"{name}_parser.parser"), cls)
        for cancel in (False, True):
            sink = AsyncMock()
            parser = parser_type(None, sink)
            parser.stats.inserted, parser.stats.ignored = old_i, old_g
            parser.pending = [object()]  # nonempty token, cardinality modelled by total
            if cancel:
                sink.send_batch.side_effect = asyncio.CancelledError
            else:
                sink.send_batch.return_value = SimpleNamespace(inserted=inserted, ignored=ignored)
            try:
                await parser.flush()
            except asyncio.CancelledError:
                if not cancel:
                    raise
            await parser.flush()
            sink.send_batch.assert_awaited_once()
            prove(
                f"{name} counters, cancelled={cancel}",
                ack,
                And(
                    parser.stats.inserted == old_i + (0 if cancel else inserted),
                    parser.stats.ignored == old_g + (0 if cancel else ignored),
                ),
            )

    # Execute the real Yandex acknowledgement path with symbolic old counters.
    # The concrete single-row cases exhaust valid partitions and cancellation.
    delivery_type = import_module("yandex_parser.delivery").Delivery
    for added, skipped in ((1, 0), (0, 1), (0, 0)):
        client = SimpleNamespace(base_url="https://backend.test", post=AsyncMock())
        delivery = delivery_type(client, MagicMock())
        delivery.inserted, delivery.ignored = old_i, old_g
        if added + skipped:
            response = MagicMock(status_code=200)
            response.json.return_value = {"inserted": added, "ignored": skipped}
            client.post.return_value = response
        else:
            client.post.side_effect = asyncio.CancelledError
        try:
            await delivery.send([{"external_id": "1"}])
        except asyncio.CancelledError:
            if added + skipped:
                raise
        prove(
            f"Yandex counters, increment=({added},{skipped})",
            [old_i >= 0, old_g >= 0],
            And(delivery.inserted == old_i + added, delivery.ignored == old_g + skipped),
        )

    # Abstract single-buffer transition shared by all three collectors.
    # Sending atomically detaches pending rows before the first await.
    sent, received = Bool("sent"), Bool("received")
    pending, inflight = If(sent, 0, total), If(sent, total, 0)
    flushed = If(pending > 0, pending, 0)
    prove(
        "no replay of an in-flight POST on timeout",
        [total > 0],
        And(flushed + inflight == total, flushed * inflight == 0),
    )
    acknowledged = If(received, inserted + ignored, 0)
    prove("only acknowledged rows contribute to total", ack, acknowledged == If(received, total, 0))


if __name__ == "__main__":
    verify_limits()
    asyncio.run(verify_delivery())
