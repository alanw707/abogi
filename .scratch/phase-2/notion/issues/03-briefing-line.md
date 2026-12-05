# 03: Notion in the briefing

**What to build:** One Notion line in the morning briefing, after the hub's site lines, from the bot's own connector. See [the spec](../../issues/21-spec-notion.md).

**Blocked by:** 01.

**Status:** done

- [x] Overdue and due-today tasks (up to 3 names) and the count waiting on others.
- [x] Left out, with a log line, when Notion cannot be read.
- [x] The bot builds the connector from `.env`; README rows and a Notion section.
- [x] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
