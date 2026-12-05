# 03: Threads, the 24-hour wait and the briefing

**What to build:** A thread per errand, the owner's messages there marked with the errand, a 24-hour hold for that turn's step, spoken questions, and the briefing's errand lines. See [the spec](../../issues/25-spec-errands.md).

**Blocked by:** 01.

**Status:** done

- [x] Thread messages accepted and marked; approvals stay in the thread.
- [x] Held steps carry their own time to live.
- [x] Briefing: errands waiting on the owner, and stale copies once.
- [x] README. `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
