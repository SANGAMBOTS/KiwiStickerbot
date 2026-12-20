import asyncio
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase

from aiohttp.test_utils import TestClient, TestServer

from bot_health import health_app


class BotHealthTests(IsolatedAsyncioTestCase):
    async def test_monitor(self):
        started = asyncio.Event()
        bot = SimpleNamespace(is_connected=True, is_initialized=True,
                              session=SimpleNamespace(is_started=started))
        async with TestClient(TestServer(health_app(bot))) as client:
            self.assertEqual((await client.head("/health")).status, 503)
            started.set()
            for path in ("/", "/health"):
                result = await client.get(path)
                self.assertEqual(result.status, 200)
                self.assertEqual(await result.json(), {"status": "ok"})
                self.assertEqual(result.headers["Cache-Control"], "no-store")
                head = await client.head(path)
                self.assertEqual(head.status, 200)
                self.assertEqual(await head.read(), b"")
            started.clear()
            self.assertEqual((await client.get("/health")).status, 503)
            started.set()
            bot.is_connected = False
            self.assertEqual((await client.head("/")).status, 503)
            self.assertEqual((await client.post("/health")).status, 405)
            self.assertEqual((await client.get("/.env")).status, 404)
