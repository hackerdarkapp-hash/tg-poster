# Telegram Scheduled Poster

A Python 3.11+ Telegram scheduled poster that sends messages to fewer than 30 configured groups through a personal Telegram User API account. A private control bot manages the local state and never sends messages to groups.

## Requirements

- Python 3.11 or newer
- A Telegram account and a phone number able to sign in
- Telegram API credentials from [my.telegram.org](https://my.telegram.org)
- A control bot token from BotFather
- Two Telethon `StringSession` values: one for the personal poster account and one for the control bot

Only Telethon is used as a runtime dependency.

## Environment variables

The application does not read `config.json` and does not create Telethon `.session` files. Configure these environment variables in your shell, Render service, or another secret manager:

| Variable | Required | Purpose |
|---|---:|---|
| `TELEGRAM_API_ID` | Yes | Numeric API ID from my.telegram.org |
| `TELEGRAM_API_HASH` | Yes | API hash from my.telegram.org |
| `TELEGRAM_BOT_TOKEN` | Yes | Token created by BotFather |
| `TELEGRAM_OWNER_ID` | Yes | Your numeric ID from @userinfobot |
| `POSTER_SESSION` | Yes | StringSession for the personal user account |
| `CONTROL_BOT_SESSION` | Yes | StringSession for the control bot account |
| `STATE_PATH` | No | Writable state path; defaults to `./state.json` |
| `LOG_PATH` | No | Log path; defaults to `./poster.log` |

Copy `.env.example` as a reference only. Do not commit a real `.env` file.

## Create StringSession values

Create the sessions on a trusted computer, not on a public server. Install the dependency and run this script twice with different session names:

```bash
python3 -m venv venv
. venv/bin/activate
pip install -r requirements.txt
python
```

For the personal user session, paste:

```python
from telethon.sync import TelegramClient
from telethon.sessions import StringSession
api_id = int(input("API ID: "))
api_hash = input("API hash: ").strip()
with TelegramClient(StringSession(), api_id, api_hash) as client:
    print("POSTER_SESSION=" + client.session.save())
```

Run the same code for a bot session, but initialize it with BotFather's token:

```python
from telethon.sync import TelegramClient
from telethon.sessions import StringSession
api_id = int(input("API ID: "))
api_hash = input("API hash: ").strip()
bot_token = input("Bot token: ").strip()
with TelegramClient(StringSession(), api_id, api_hash) as client:
    client.start(bot_token=bot_token)
    print("CONTROL_BOT_SESSION=" + client.session.save())
```

Keep both printed session strings secret. Anyone who obtains the user session can access that Telegram account. Revoke the session from Telegram's active sessions if it is exposed.

## Run locally

Export the variables before starting either process:

```bash
export TELEGRAM_API_ID="..."
export TELEGRAM_API_HASH="..."
export TELEGRAM_BOT_TOKEN="..."
export TELEGRAM_OWNER_ID="..."
export POSTER_SESSION="..."
export CONTROL_BOT_SESSION="..."
python poster.py
```

In a second terminal with the same variables:

```bash
python bot.py
```

Send `/start` to the control bot from the configured owner account. Add group usernames, invite links, or numeric IDs, add one or more texts, set an interval from 1 to 1440 minutes, and toggle the poster to **RUNNING**.

## Render deployment

The repository includes `render.yaml` configured as a **Free Web Service**. It runs `service.py`, which starts both `poster.py` and `bot.py` in one process and exposes a minimal `/health` endpoint required by Render.

During the first Blueprint setup, Render prompts for every variable declared with `sync: false`: `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_OWNER_ID`, `POSTER_SESSION`, and `CONTROL_BOT_SESSION`. Enter the values in Render's secure form; do not put them in GitHub, `render.yaml`, source code, or build commands.

The free plan is for testing only: it can spin down after inactivity, may restart, and has an ephemeral filesystem. Therefore `/tmp/state.json` can be lost after a restart or redeploy. The free plan does not provide persistent disks or a Background Worker. For reliable continuous posting and durable state, use a paid Background Worker with a persistent disk.

## Verification

```bash
python -m py_compile storage.py poster.py bot.py
python -c "import storage; import poster; import bot; print('OK')"
```

## Security notes

- Never commit real environment files, API hashes, bot tokens, or StringSession values.
- Keep the control bot private and set `TELEGRAM_OWNER_ID` to your own numeric ID.
- Use this only in groups where you have permission to post and respect Telegram rules, group rules, and rate limits.
- Flood waits and slow mode responses are handled, but they must not be used to bypass platform limits.
