# 02: Alerts post in Abogi's channel

**What to build:** The Discord bot checks alerts whenever `ABOGI_DISCORD_CHANNEL` is set, and posts each new alert once in Abogi's channel. Before each post, and when it starts, it runs the privacy check from 01. When the channel is private it posts there and writes the post to the History, marked "ran alone". When it is not, it sends the alert to the owner's direct messages, and tells the owner once why; "once" resets when the channel is private again. The owner can also talk to Abogi in the channel without tagging the bot. See [the spec](../../issues/17-spec-abogis-channel.md).

**Blocked by:** 01 (A post in Abogi's channel runs alone).

**Status:** ready-for-agent

- [ ] The bot gains an unasked-work loop with one step function that takes the time. It runs every 30 seconds, and checks alerts every `ABOGI_ALERT_EVERY` seconds (default 300). It reuses the existing code-only alert check and `AlertQueue`.
- [ ] `ABOGI_DISCORD_ALERTS` is retired. With `ABOGI_DISCORD_CHANNEL` unset, the bot does no unasked work and says so once in its log.
- [ ] A new alert is posted as "Alert: …" in Abogi's channel when it is private, and recorded as "ran alone". Otherwise it goes to the owner's direct messages, with a one-time note naming the reason.
- [ ] Posts go back to the channel by themselves once the check passes again.
- [ ] The relay accepts the owner's untagged messages in Abogi's channel. Other server channels still need a tag.
- [ ] The README describes the owner's one-time setup: create the channel in the briefings group, deny View Channel to `@everyone`, allow it for the bot, put the id in `.env`, redeploy, restart the bot. It names no real channel or id.
- [ ] Tests, at the bot's step seam with a fake clock, fake agent, fake Discord poster and fake History: an alert posted once; the DM fallback with one note; the return to the channel; untagged messages accepted only in Abogi's channel.
- [ ] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
- [ ] Until 05 lands, the tray also checks alerts, so alerts may arrive both spoken and posted. That is expected in between.
