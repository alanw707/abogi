# 04: Quiet hours

**What to build:** From 22:00 to 07:00, owner's local time (`ABOGI_TIMEZONE`), the bot posts no alerts. It holds each new alert raised then, and lists the held alerts at the end of the next briefing, under a heading such as "While you were away". The list is written by code, not by the model, so nothing held is dropped or reworded. See [the spec](../../issues/17-spec-abogis-channel.md).

**Blocked by:** 03 (Briefings from the bot).

**Status:** ready-for-agent

- [ ] An alert first raised between 22:00 and 07:00 is not posted. It is held in memory.
- [ ] The next briefing ends with every held alert, including one that stopped being current overnight. The held list is then empty.
- [ ] Quiet hours are fixed: there is no setting.
- [ ] A restart loses held alerts. The ones still current are raised again by the next check, which is accepted.
- [ ] Tests, at the bot's step seam: an alert at 23:00 held and listed after the 07:00 briefing; an alert at 21:59 posted at once; an empty held list adds no heading.
- [ ] `uv run ruff check . && uv run pytest -q` pass.
