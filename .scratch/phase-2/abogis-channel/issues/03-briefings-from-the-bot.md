# 03: Briefings from the bot

**What to build:** The bot gives a briefing at each time in `ABOGI_BRIEFING_TIMES`, or at 07:00 when none is set. It composes the briefing by sending the existing briefing prompt to the hosted agent in Abogi's channel's conversation, so the owner's reply under it continues the same conversation. It posts the briefing the same way as alerts in 02: in the channel when private and recorded as "ran alone", otherwise in the owner's direct messages. See [the spec](../../issues/17-spec-abogis-channel.md).

**Blocked by:** 02 (Alerts post in Abogi's channel).

**Status:** ready-for-agent

- [ ] The bot reads `ABOGI_BRIEFING_TIMES`. Empty means 07:00, and times the owner sets are kept.
- [ ] Each time fires once a day, and only within 30 minutes of it (the existing `Briefings` rule).
- [ ] The times that fired today are saved in a small state file in the git-ignored owner-data folder, so a restart does not repeat a briefing.
- [ ] The briefing is asked for in Abogi's channel's conversation (the relay's chain for that channel), so "tell me more about the second meeting" works as a reply.
- [ ] A long briefing is split into Discord-sized posts.
- [ ] Tests, at the bot's step seam: the 07:00 default; set times; once a day across a restart; skipped when more than 30 minutes late; the reply continuing the chain; the DM fallback.
- [ ] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
