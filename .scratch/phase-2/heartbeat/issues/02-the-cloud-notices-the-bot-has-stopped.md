# 02: The cloud notices the bot has stopped

**What to build:** A small Azure Function keeps the time of the bot's last heartbeat. A timer checks it every 5 minutes. After 15 minutes without one, it sends the owner one Discord DM saying when the bot last checked in, and one more when it is back. `scripts/deploy-watch.sh` sets it up and writes the heartbeat URL into `.env`. See [the spec](../../issues/18-spec-heartbeat.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] `abogi.watch` has `beat(state, now)` and `check(state, now)`, pure, with no imports from the rest of Abogi, returning the new state and the message to send if any.
- [x] `cloud/watch/function_app.py`: an HTTP route `heartbeat` (function key) and a 5-minute timer; state in one blob; the bot token read from Key Vault with the app's managed identity; a DM to the owner with no mentions.
- [x] `scripts/deploy-watch.sh` creates the storage account and the Flex Consumption function app in an existing resource group, grants `Key Vault Secrets User`, sets the settings, deploys the code with `abogi/watch.py` copied in, and writes `ABOGI_HEARTBEAT_URL` into `.env` without printing it.
- [x] Tests for the watch logic: nothing before a first heartbeat; nothing at 14 minutes; one "stopped" message after 15; one "back" message; times in the owner's zone.
- [x] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
