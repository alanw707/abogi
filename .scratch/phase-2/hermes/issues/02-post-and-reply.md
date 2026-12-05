# 02: Post, read the reply, report

**What to build:** The runner posts the approved message, reads Hermes's replies by its user id, and marks the errand waiting, done or stopped. See [the spec](../../issues/28-spec-hermes-errands.md).

**Blocked by:** 01.

**Status:** done

- [x] Waiting on a question, done otherwise, stopped after two hours; restart keeps it.
- [x] Not counted toward the two sessions; no pull request.
- [x] README. `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
