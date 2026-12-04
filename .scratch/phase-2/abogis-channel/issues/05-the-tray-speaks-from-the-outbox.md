# 05: The tray speaks from the outbox

**What to build:** The bot appends each briefing and alert to the outbox, whether it went to the channel or to the direct messages. The voice tray stops keeping briefing times and checking alerts. Instead it reads the outbox every 30 seconds and speaks a new item, but only if the PC was used in the last 10 minutes: an alert whole, or a briefing's first three lines followed by "The rest is in Discord." Otherwise it marks the item seen and stays quiet. Each alert now reaches the owner from one process. See [the spec](../../issues/17-spec-abogis-channel.md).

**Blocked by:** 03 (Briefings from the bot).

**Status:** ready-for-agent

- [ ] The outbox is JSON lines with `id`, `at`, `kind` (`briefing` or `alert`) and `text`. It sits in the checkout's git-ignored owner-data folder by default, and `ABOGI_OUTBOX` overrides it. The bot keeps the last 200 items, rewriting through a temporary file and a rename.
- [ ] The tray no longer reads `ABOGI_BRIEFING_TIMES` or runs the alert check.
- [ ] A pure function takes the outbox items, the last-seen id, the time and the minutes since the PC was last used. It returns what to speak and the new last-seen id.
- [ ] On start, everything already in the outbox is marked seen. A trimmed outbox whose last-seen id is gone does not replay old items.
- [ ] Speaking goes through the voice session's announce, only when idle, as today. The prompts tell the agent to say the text as written, and the agent's instructions say the same.
- [ ] The last-seen id is kept in the tray's state folder on Windows.
- [ ] Tests: the outbox reader as a pure function (first read, PC used or not, alert whole, briefing cut to three lines, trimmed outbox); the bot's outbox writing and trimming at the bot's step seam.
- [ ] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
