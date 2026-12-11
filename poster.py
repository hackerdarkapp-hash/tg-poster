"""Scheduled Telegram group poster using a personal User API account."""
from __future__ import annotations

import asyncio
import json
import logging
import random
from pathlib import Path
from typing import Any

from telethon import TelegramClient
from telethon.errors import ChatWriteForbiddenError, FloodWaitError, SlowModeWaitError
from telethon.tl.functions.channels import GetFullChannelRequest
from telethon.tl.functions.messages import GetFullChatRequest
from telethon.tl.types import Channel, Chat

from storage import read_state

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
LOG_PATH = BASE_DIR / "poster.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("poster")


def load_config() -> dict[str, Any]:
    try:
        config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError("config.json is missing; copy config.example.json and fill it in") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("config.json is not valid JSON") from exc
    if not isinstance(config, dict):
        raise RuntimeError("config.json must contain a JSON object")
    if not isinstance(config.get("api_id"), int) or config["api_id"] <= 0:
        raise RuntimeError("config.json api_id must be a positive integer")
    if not isinstance(config.get("api_hash"), str) or not config["api_hash"].strip():
        raise RuntimeError("config.json api_hash is required")
    return config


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
    client = TelegramClient(str(BASE_DIR / "poster_session"), config["api_id"], config["api_hash"])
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
