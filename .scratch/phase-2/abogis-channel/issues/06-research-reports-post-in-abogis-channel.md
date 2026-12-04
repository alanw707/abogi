# 06: Research reports post in Abogi's channel

**What to build:** When Abogi researches a question, the owner still hears the short summary. The full report is posted in Abogi's channel in Discord-sized pieces, after the privacy check from 01, and recorded in the History as "ran alone". If the channel is not private, the report goes to the owner's direct messages. If neither is configured, Abogi says the report could not be posted. Research no longer saves a Gmail draft; Abogi drafts an email of a report only when asked. See [the spec](../../issues/17-spec-abogis-channel.md).

**Blocked by:** 01 (A post in Abogi's channel runs alone).

**Status:** ready-for-agent

- [ ] The research skill posts the report through the Discord connector, split into Discord-sized pieces, and records it as "ran alone".
- [ ] Fallback to the owner's direct messages when the channel is not private. A plain "could not be posted" when nothing is configured.
- [ ] No Gmail draft is saved by research.
- [ ] The research tool's description, and what Abogi may say about itself, say where the report goes, so "where is the report?" is answered correctly.
- [ ] Tests, extending the research tests: the report posted in pieces with no draft saved; the DM fallback; nothing configured.
- [ ] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
