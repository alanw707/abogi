# 02: Reading around a tag

**What to build:** When the owner tags Abogi in a project's channel, the bot adds the channel's name and last 20 messages to the turn; the Notebook finds an entry by its Discord channel. See [the spec](../../issues/22-spec-project-report.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] The context text: channel name, messages labelled as information, then the owner's message.
- [x] Only when tagged outside Abogi's channel and DMs.
- [x] `find` matches the Discord field.
- [x] README. `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
