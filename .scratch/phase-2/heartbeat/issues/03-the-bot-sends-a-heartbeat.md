# 03: The bot sends a heartbeat

**What to build:** With `ABOGI_HEARTBEAT_URL` set, the Discord bot posts to it every 5 minutes from its own event loop, so a stopped or hung bot stops the heartbeat. Without the setting it sends none and says so once in its log. See [the spec](../../issues/18-spec-heartbeat.md).

**Blocked by:** None (the URL comes from 02's deploy, but the code does not need it).

**Status:** done

- [x] A heartbeat step that takes the time: sends at start and every 5 minutes after, not every step.
- [x] A failed call is logged once until a call succeeds; it never stops the bot.
- [x] The README lists `ABOGI_HEARTBEAT_URL` and how it is set (by `scripts/deploy-watch.sh`).
- [x] Tests with a fake clock and fake sender: the timing, the failure logged once, nothing when not configured.
- [x] `uv run ruff check . && uv run pytest -q` pass.
