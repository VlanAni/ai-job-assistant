import asyncio
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from habr_parser.site import HabrSite, ORIGIN


class SiteTest(unittest.IsolatedAsyncioTestCase):
    async def test_transient_failure_then_success(self):
        statuses = iter([429, 503, 200])
        def serve(req):
            return httpx.Response(next(statuses), headers={"Retry-After": "8"}, json={"list": []})
        async with httpx.AsyncClient(base_url=ORIGIN, transport=httpx.MockTransport(serve)) as client:
            with patch.object(asyncio, "sleep", new_callable=AsyncMock) as sleep:
                self.assertEqual(await HabrSite(client, delay=0).suggestions("skills", "prefix"), [])
                self.assertEqual(sum(call.args == (8,) for call in sleep.await_args_list), 2)

    async def test_removed_and_malformed_detail(self):
        async def posting(status):
            transport = httpx.MockTransport(lambda req: httpx.Response(status, text="<html></html>"))
            async with httpx.AsyncClient(base_url=ORIGIN, transport=transport) as client:
                return await HabrSite(client).posting("101")
        for status in (404, 410):
            self.assertIsNone(await posting(status))
        with self.assertRaisesRegex(ValueError, "Missing JobPosting"):
            await posting(200)

    async def test_pagination_mismatch(self):
        def serve(req):
            return httpx.Response(200, json={"list": [], "meta": {"currentPage": 1, "totalPages": 4}})
        async with httpx.AsyncClient(base_url=ORIGIN, transport=httpx.MockTransport(serve)) as client:
            with self.assertRaisesRegex(ValueError, "Unexpected empty"):
                _ = [row async for row in HabrSite(client).listings([("type", "all")])]
