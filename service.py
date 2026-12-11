"""Run the Telegram poster and control bot in one Render worker."""
from __future__ import annotations

import asyncio

import bot
import poster


async def main() -> None:
    await asyncio.gather(poster.main(), bot.main())


if __name__ == "__main__":
    asyncio.run(main())
