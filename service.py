"""Run the Telegram poster, control bot, and a Render health endpoint."""
from __future__ import annotations

import asyncio
import os

import bot
import poster


async def health_handler(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    """Return a minimal HTTP response so Render can keep the web service reachable."""
    try:
        await reader.read(4096)
        response = (
            "HTTP/1.1 200 OK\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n"
            "Content-Length: 2\r\n"
            "Connection: close\r\n\r\n"
            "OK"
        )
        writer.write(response.encode("ascii"))
        await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


async def main() -> None:
    port = int(os.getenv("PORT", "10000"))
    server = await asyncio.start_server(health_handler, "0.0.0.0", port)
    poster_task = asyncio.create_task(poster.main(), name="poster")
    bot_task = asyncio.create_task(bot.main(), name="control-bot")
    try:
        async with server:
            await asyncio.gather(server.serve_forever(), poster_task, bot_task)
    finally:
        for task in (poster_task, bot_task):
            if not task.done():
                task.cancel()
        await asyncio.gather(poster_task, bot_task, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
