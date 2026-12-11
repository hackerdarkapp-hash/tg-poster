# Telegram Scheduled Poster

A small Python 3.11+ service that periodically sends one configured message to fewer than 30 Telegram groups using a personal Telegram User API account. A separate private control bot edits the local state only; it never sends messages to groups.

## Requirements

- Python 3.11 or newer
- A Telegram account and a phone number able to sign in
- Telegram API credentials from [my.telegram.org](https://my.telegram.org)
- A control bot token from BotFather

Only Telethon is used as a runtime dependency.

## Setup

1. Create an application at [my.telegram.org](https://my.telegram.org): sign in, open **API development tools**, and copy the numeric `api_id` and `api_hash`.
2. In Telegram, open **@BotFather**, run `/newbot`, follow the prompts, and copy the bot token.
3. Open **@userinfobot** and copy your numeric Telegram user ID as `owner_id`.
4. Install dependencies:

   ```bash
   python3 -m venv venv
   . venv/bin/activate
   pip install -r requirements.txt
   ```

5. Copy the template and edit it:

   ```bash
   cp config.example.json config.json
   ```

   Put the numeric `api_id`, the `api_hash`, the BotFather `bot_token`, and your numeric `owner_id` in `config.json`.

## Run

Run `poster.py` first. On its first run Telethon asks for the phone number, login code, and possibly a 2FA password. This creates `poster_session.session`; it is ignored by Git.

```bash
python poster.py
```

After the user session is authorized, run the control bot in another terminal:

```bash
python bot.py
```

Send `/start` to the bot from the configured owner account. Add group usernames, invite links, or numeric IDs, add one or more texts, set an interval from 1 to 1440 minutes, and toggle the poster to **RUNNING**. `state.json` is created and maintained automatically.

## Verification

```bash
python -m py_compile storage.py poster.py bot.py
python -c "import storage; import poster; import bot; print('OK')"
```

## Security notes

- Never commit `config.json`, session files, or `state.json`; they are excluded in `.gitignore`.
- Treat the Telethon session file like a password: anyone with it may access the Telegram account.
- Keep the control bot private and use a long, random BotFather token.
- Set `owner_id` to your own numeric Telegram ID. The bot rejects all other users.
- Use this only in groups where you have permission to post and respect Telegram rules, group rules, and rate limits.
- Keep `jitter_seconds` positive to reduce bursty traffic. Flood waits and slow mode responses are handled, but they should not be used to bypass platform limits.
