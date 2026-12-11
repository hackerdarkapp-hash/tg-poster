"""Private Telegram control bot; it only edits state.json and never posts to groups."""
from __future__ import annotations

import asyncio
import os
from typing import Any

from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession

from storage import read_state, update

pending: dict[int, str] = {}


def load_config() -> dict[str, Any]:
    try:
        api_id = int(os.environ["TELEGRAM_API_ID"])
        owner_id = int(os.environ["TELEGRAM_OWNER_ID"])
    except KeyError as exc:
        raise RuntimeError(f"{exc.args[0]} environment variable is required") from exc
    except ValueError as exc:
        raise RuntimeError("TELEGRAM_API_ID and TELEGRAM_OWNER_ID must be integers") from exc
    if api_id <= 0 or owner_id <= 0:
        raise RuntimeError("TELEGRAM_API_ID and TELEGRAM_OWNER_ID must be positive integers")
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    session = os.getenv("CONTROL_BOT_SESSION", "").strip()
    if not api_hash:
        raise RuntimeError("TELEGRAM_API_HASH environment variable is required")
    if not bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is required")
    if not session:
        raise RuntimeError("CONTROL_BOT_SESSION environment variable is required")
    return {
        "api_id": api_id,
        "api_hash": api_hash,
        "bot_token": bot_token,
        "owner_id": owner_id,
        "session": session,
    }


def is_owner(event: events.common.EventCommon, owner_id: int) -> bool:
    return getattr(event, "sender_id", None) == owner_id


def label(value: Any) -> str:
    return str(value).strip()[:80]


def panel_buttons() -> list[list[Button]]:
    return [
        [Button.inline("▶/⏸ Toggle running", b"toggle"), Button.inline("↻ Refresh", b"refresh")],
        [Button.inline("＋ Add group", b"add_group"), Button.inline("－ Remove group", b"remove_group")],
        [Button.inline("＋ Add text", b"add_text"), Button.inline("－ Remove text", b"remove_text")],
        [Button.inline("Set interval", b"interval")],
    ]


def panel_text() -> str:
    state = read_state()
    targets = state.get("targets", [])
    messages = state.get("messages", [])
    target_lines = "\n".join(f"{i + 1}. {label(v)}" for i, v in enumerate(targets)) or "(none)"
    message_lines = "\n".join(f"{i + 1}. {label(v)}" for i, v in enumerate(messages)) or "(none)"
    return (
        "Telegram Poster Control\n\n"
        f"Status: {'RUNNING' if state.get('running') else 'STOPPED'}\n"
        f"Interval: {state.get('interval_minutes')} minutes\n"
        f"Jitter: {state.get('jitter_seconds')} seconds\n\n"
        f"Groups ({len(targets)}):\n{target_lines}\n\n"
        f"Messages ({len(messages)}):\n{message_lines}"
    )


async def redraw(event: Any) -> None:
    text, buttons = panel_text(), panel_buttons()
    if getattr(event, "data", None) is not None:
        await event.edit(text, buttons=buttons)
    else:
        await event.respond(text, buttons=buttons)


def numbered_buttons(kind: str, values: list[Any]) -> list[list[Button]]:
    rows = [[Button.inline(f"{i + 1}. {label(value)[:45]}", f"{kind}:{i}".encode())] for i, value in enumerate(values)]
    rows.append([Button.inline("Cancel", b"cancel")])
    return rows


async def request_input(event: Any, kind: str, prompt: str) -> None:
    pending[event.sender_id] = kind
    await event.edit(prompt, buttons=[[Button.inline("Cancel", b"cancel")]])


def parse_index(data: bytes, prefix: str, length: int) -> int | None:
    try:
        index = int(data.decode().split(":", 1)[1])
        return index if 0 <= index < length else None
    except (ValueError, IndexError, UnicodeDecodeError):
        return None


def build_client(config: dict[str, Any]) -> TelegramClient:
    return TelegramClient(
        StringSession(config["session"]), config["api_id"], config["api_hash"]
    )


async def main() -> None:
    config = load_config()
    owner_id = config["owner_id"]
    client = build_client(config)

    @client.on(events.NewMessage(pattern=r"^/start$"))
    async def start(event: events.NewMessage.Event) -> None:
        if is_owner(event, owner_id):
            await redraw(event)

    @client.on(events.CallbackQuery())
    async def callback(event: events.CallbackQuery.Event) -> None:
        if not is_owner(event, owner_id):
            await event.answer("Not authorized", alert=True)
            return
        data = event.data
        state = read_state()
        if data == b"toggle":
            update(running=not state.get("running", False))
            await event.answer("Updated")
            await redraw(event)
        elif data == b"refresh":
            await event.answer()
            await redraw(event)
        elif data == b"cancel":
            pending.pop(owner_id, None)
            await event.answer("Cancelled")
            await redraw(event)
        elif data == b"add_group":
            await request_input(event, "add_group", "Send a group username, invite link, or numeric ID.")
        elif data == b"add_text":
            await request_input(event, "add_text", "Send the message text to add.")
        elif data == b"interval":
            await request_input(event, "interval", "Send interval in minutes (1–1440).")
        elif data == b"remove_group":
            await event.edit("Choose a group to remove:", buttons=numbered_buttons("rg", state.get("targets", [])))
        elif data == b"remove_text":
            await event.edit("Choose a message to remove:", buttons=numbered_buttons("rt", state.get("messages", [])))
        elif data.startswith(b"rg:"):
            index = parse_index(data, "rg", len(state.get("targets", [])))
            if index is not None:
                targets = list(state["targets"]); targets.pop(index); update(targets=targets)
            await redraw(event)
        elif data.startswith(b"rt:"):
            index = parse_index(data, "rt", len(state.get("messages", [])))
            if index is not None:
                messages = list(state["messages"]); messages.pop(index); update(messages=messages)
            await redraw(event)
        await event.answer()

    @client.on(events.NewMessage())
    async def input_message(event: events.NewMessage.Event) -> None:
        if not is_owner(event, owner_id) or event.raw_text.startswith("/"):
            return
        kind = pending.pop(owner_id, None)
        if kind is None:
            return
        value = event.raw_text.strip()
        if not value:
            await event.respond("Input cannot be empty.", buttons=panel_buttons())
            return
        state = read_state()
        if kind == "add_group":
            targets = list(state.get("targets", []))
            if value not in targets and len(targets) < 30:
                targets.append(value); update(targets=targets)
            await event.respond(panel_text(), buttons=panel_buttons())
        elif kind == "add_text":
            messages = list(state.get("messages", []))
            if value not in messages:
                messages.append(value); update(messages=messages)
            await event.respond(panel_text(), buttons=panel_buttons())
        elif kind == "interval":
            try:
                minutes = int(value)
            except ValueError:
                minutes = 0
            if not 1 <= minutes <= 1440:
                await event.respond("Interval must be an integer from 1 to 1440.", buttons=panel_buttons())
            else:
                update(interval_minutes=minutes)
                await event.respond(panel_text(), buttons=panel_buttons())

    await client.start(bot_token=config["bot_token"])
    print("control bot connected")
    try:
        await client.run_until_disconnected()
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
