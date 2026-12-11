"""Scheduled Telegram group poster using a personal User API account."""
from __future__ import annotations

import asyncio
import logging
import os
import random
from pathlib import Path
from typing import Any

from telethon import TelegramClient
from telethon.errors import ChatWriteForbiddenError, FloodWaitError, SlowModeWaitError
from telethon.sessions import StringSession
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.tl.functions.messages import GetFullChatRequest
from telethon.tl.types import Channel, Chat

from storage import read_state

BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = Path(os.getenv("LOG_PATH", str(BASE_DIR / "poster.log")))
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("poster")


def load_config() -> dict[str, Any]:
    try:
        api_id = int(os.environ["TELEGRAM_API_ID"])
    except KeyError as exc:
        raise RuntimeError("TELEGRAM_API_ID environment variable is required") from exc
    except ValueError as exc:
        raise RuntimeError("TELEGRAM_API_ID must be a positive integer") from exc
    if api_id <= 0:
        raise RuntimeError("TELEGRAM_API_ID must be a positive integer")
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    session = os.getenv("POSTER_SESSION", "").strip()
    if not api_hash:
        raise RuntimeError("TELEGRAM_API_HASH environment variable is required")
    if not session:
        raise RuntimeError("POSTER_SESSION environment variable is required")
    return {"api_id": api_id, "api_hash": api_hash, "session": session}


async def resolve_target(client: TelegramClient, target: Any) -> Any | None:
    try:
        entity = await client.get_entity(target)
        if not isinstance(entity, (Channel, Chat)):
            log.warning("✖ %r is not a group/channel; skipped", target)
            return None
        full = None
        if isinstance(entity, Channel):
            full = await client(GetFullChannelRequest(entity))
        elif isinstance(entity, Chat):
            full = await client(GetFullChatRequest(entity.id))
        rights = getattr(getattr(full, "full_chat", None), "default_banned_rights", None)
        if rights is None:
            rights = getattr(entity, "default_banned_rights", None)
        if rights is not None and getattr(rights, "send_messages", False):
            log.warning("✖ %r does not allow sending; skipped", target)
            return None
        return entity
    except Exception as exc:
        log.warning("✖ could not resolve %r: %s", target, exc)
        return None


def pick_message(messages: list[Any]) -> str | None:
    texts = [str(item).strip() for item in messages if str(item).strip()]
    return random.choice(texts) if texts else None


async def send_one(client: TelegramClient, entity: Any, text: str) -> bool:
    try:
        await client.send_message(entity, text, link_preview=False)
        return True
    except FloodWaitError as exc:
        log.warning("⏳ Flood wait: sleeping %s seconds before one retry", exc.seconds)
        await asyncio.sleep(exc.seconds)
        try:
            await client.send_message(entity, text, link_preview=False)
            return True
        except Exception as retry_exc:
            log.error("✖ retry failed: %s", retry_exc)
    except SlowModeWaitError as exc:
        log.warning("⏳ slow mode requires %s seconds", exc.seconds)
    except ChatWriteForbiddenError:
        log.warning("✖ writing is forbidden in this chat")
    except Exception as exc:
        log.error("✖ send failed: %s", exc)
    return False


async def run_cycle(client: TelegramClient) -> None:
    state = read_state()
    if not state.get("running", False):
        log.info("⏳ poster is stopped")
        return
    message = pick_message(state.get("messages", []))
    targets = state.get("targets", [])
    if not message or not targets:
        log.warning("⏳ running but no message or targets are configured")
        return
    for index, target in enumerate(targets):
        entity = await resolve_target(client, target)
        if entity is not None:
            ok = await send_one(client, entity, message)
            log.info("✔ sent to %r", target) if ok else log.warning("✖ not sent to %r", target)
        if index < len(targets) - 1:
            jitter = max(0, int(state.get("jitter_seconds", 40))) + random.randint(0, 25)
            await asyncio.sleep(jitter)


async def main() -> None:
    config = load_config()
    client = TelegramClient(
        StringSession(config["session"]), config["api_id"], config["api_hash"]
    )
    try:
        await client.start()
        log.info("poster account connected")
        while True:
            await run_cycle(client)
            state = read_state()
            interval = max(60, int(state.get("interval_minutes", 10)) * 60)
            await asyncio.sleep(interval)
    except KeyboardInterrupt:
        log.info("poster stopped by keyboard interrupt")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
