"""Small HTTP monitor running on the Telegram client's event loop."""
import os

from aiohttp import web


def health_app(bot):
    async def check(request):
        session = getattr(bot, "session", None)
        ready = bool(
            bot.is_connected
            and bot.is_initialized
            and session
            and session.is_started.is_set()
        )
        return web.json_response(
            {"status": "ok" if ready else "unavailable"},
            status=200 if ready else 503,
            headers={"Cache-Control": "no-store"},
        )

    server = web.Application()
    for path in ("/", "/health"):
        server.router.add_get(path, check)  # aiohttp also handles HEAD.
    return server


async def run_with_health(bot, idle):
    port = int(os.getenv("PORT", "8080"))
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535")
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    runner = web.AppRunner(health_app(bot), access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, host, port).start()
        print(f"Bot health endpoint listening on {host}:{port}/health")
        await idle()
    finally:
        await runner.cleanup()
