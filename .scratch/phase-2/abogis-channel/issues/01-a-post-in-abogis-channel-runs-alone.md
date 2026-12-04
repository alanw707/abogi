# 01: A post in Abogi's channel runs alone

**What to build:** When the owner asks Abogi to post something in Abogi's own channel, the post runs at once, with no read-back. This happens only if the channel is private. The History records the post, marked "ran alone". A post anywhere else, or in Abogi's channel when it is not private, is held for "Abogi, approve" as today. This brings in three parts of [the spec](../../issues/17-spec-abogis-channel.md):

- the core's check on arguments ([ADR 0005](../../../../docs/adr/0005-private-steps-run-alone.md));
- the privacy check, which the bot and the research skill reuse later;
- the "ran alone" mark in the History.

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

- [ ] A tool may carry a check on its arguments, which may be a coroutine, that says whether this call is outward. A tool without one keeps its fixed `outward` flag. A check that raises counts as outward.
- [ ] A call whose check says "not outward" runs without being held. The core then passes its read-back and output to a `ran_alone` callback. The hosted app's callback writes them to the History, marked "ran alone".
- [ ] The privacy check is a pure function over Discord's server, roles, channel overwrites, the owner's id and the bot's id and roles. It returns "private", or "not private" with a short reason. It follows the five rules in the spec. Any role other than the bot's own that can view the channel counts as someone else. An error fetching the data counts as not private.
- [ ] `post_to_discord` is not outward only when its channel resolves to `ABOGI_DISCORD_CHANNEL` and the privacy check passes. The other Discord tools stay outward. Its description says that posts in Abogi's own channel run without approval.
- [ ] `ABOGI_DISCORD_CHANNEL` and `ABOGI_DISCORD_OWNER_ID` are passed through to the hosted agent by the deploy script.
- [ ] `recent_actions` shows which steps ran alone, and its description no longer says "after approval" only.
- [ ] Tests: the loop with a fake tool (check passes, fails, raises); the privacy check over Discord-shaped JSON (each of the spec's cases); `post_to_discord`'s check with a fake fetch; a ran-alone entry in the History.
- [ ] `uv run ruff check . && uv run pytest -q` pass. No owner data (ids, names) in any committed file.
