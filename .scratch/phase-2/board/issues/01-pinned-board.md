# 01: The pinned board

**What to build:** The board in [the spec](../../issues/26-spec-board.md): render, post and pin, edit on change, repost when gone, held steps written by the hosted agent, today's alerts, Notion tasks due.

**Blocked by:** None (can start immediately).

**Status:** done

- [x] Four sections in order; fits one message, cut and logged when not.
- [x] Edited only on change, once a minute at most, only while private.
- [x] The hosted agent writes held steps to the store.
- [x] README. `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
