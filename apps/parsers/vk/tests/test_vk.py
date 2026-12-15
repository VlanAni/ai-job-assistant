import io
import json
import unittest
from datetime import UTC, datetime
from pathlib import Path

import httpx
from vk_parser.parser import VKParser
from vk_parser.sink import VacancySink
from vk_parser.source import LIST, VKSource

FIXTURES = Path(__file__).parent / "fixtures"


class VKTests(unittest.IsolatedAsyncioTestCase):
    async def test_named_filters_to_batch_and_repeat(self):
        now = datetime.now(UTC)
        calls = []
        batches = []
        def vk(request):
            if request.url.path == LIST:
                calls.append(dict(request.url.params))
                return httpx.Response(200, content=(FIXTURES / "list.json").read_bytes())
            self.assertEqual(request.url.path, "/vacancy/808/")
            return httpx.Response(200, text=(FIXTURES / "detail.html").read_text().replace("2026-11-12", now.date().isoformat()))
        def backend(request):
            self.assertEqual(request.url.path, "/api/v1/vacancies/batch")
            self.assertEqual(request.headers["X-Parser-Api-Key"], "fixture")
            batches.append(json.loads(request.content))
            return httpx.Response(200, json={"inserted": int(len(batches) == 1), "ignored": int(len(batches) > 1)})
        async with httpx.AsyncClient(base_url="https://team.vk.company", transport=httpx.MockTransport(vk)) as client:
            async with httpx.AsyncClient(base_url="https://backend.test/api/v1/", transport=httpx.MockTransport(backend),
                                         headers={"X-Parser-Api-Key": "fixture"}) as api:
                parser = VKParser(VKSource(client, 0), VacancySink(client=api),
                                  clock=lambda: now)
                first = await parser.run(filters={"town":"москва","specialty":"Дизайн"})
                second = await parser.run(filters={"town":"1","specialty":"273"})
        self.assertEqual((first.inserted, second.ignored), (1, 1))
        self.assertEqual(len(calls), 3)
        self.assertEqual((calls[1]["town"], calls[1]["specialty"]), ("1", "273"))
        self.assertEqual(batches[0], batches[1])
        row, = batches[0]["vacancies"]
        self.assertEqual((row["source"], row["external_id"], row["grade"], row["employment_types"]),
                         ("vk", "808", "MIDDLE", ["HYBRID"]))
        self.assertNotIn("salary", row)
        self.assertEqual(row["location"]["city"], "Москва")

    async def test_repeated_filters_and_pagination(self):
        from vk_parser.__main__ import options
        args = options(["--dry-run", "--city", "1", "--city", "7"])
        requests = []
        data = json.loads((FIXTURES / "list.json").read_text())
        now = datetime.now(UTC)
        def vk(request):
            if request.url.path != LIST:
                html = (FIXTURES / "detail.html").read_text().replace("2026-11-12", now.date().isoformat())
                return httpx.Response(200, text=html)
            params = request.url.params
            requests.append((params["town"], params["offset"]))
            page = dict(data)
            if params["town"] == "1" and params["offset"] == "0":
                page.update(count=2, next="?offset=1")
            return httpx.Response(200, json=page)
        async with httpx.AsyncClient(base_url="https://team.vk.company", transport=httpx.MockTransport(vk)) as client:
            stream = io.StringIO()
            stats = await VKParser(VKSource(client, 0), VacancySink(preview=stream)).run(filters={"town":args.town})
        self.assertEqual(requests, [("1","0"), ("1","1"), ("7","0")])
        self.assertEqual((stats.valid, len(stream.getvalue().splitlines())), (1, 1))

    async def test_bad_pagination_is_not_success(self):
        data = json.loads((FIXTURES / "list.json").read_text())
        data["next"] = "?offset=0"
        async with httpx.AsyncClient(base_url="https://team.vk.company", transport=httpx.MockTransport(
                lambda req: httpx.Response(200, json=data))) as client:
            with self.assertRaisesRegex(ValueError, "pagination"):
                await VKSource(client, 0).catalog()

    async def test_unrecognized_name_stops_before_ingestion(self):
        async with httpx.AsyncClient(base_url="https://team.vk.company", transport=httpx.MockTransport(
                lambda req: httpx.Response(200, content=(FIXTURES / "list.json").read_bytes()))) as client:
            parser = VKParser(VKSource(client, 0), VacancySink(preview=io.StringIO()))
            with self.assertRaisesRegex(ValueError, "Unknown or ambiguous"):
                await parser.run(filters={"town":"missing"})

    async def test_service_failure_propagates(self):
        async with httpx.AsyncClient(base_url="https://team.vk.company", transport=httpx.MockTransport(
                lambda req: httpx.Response(503))) as client:
            with self.assertRaises(httpx.HTTPStatusError):
                await VKSource(client, 0).catalog()
