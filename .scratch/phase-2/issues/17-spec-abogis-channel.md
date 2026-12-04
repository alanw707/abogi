# Spec: Abogi's channel

Type: spec
Status: ready-for-agent
Label: ready-for-agent
Slice: 1 of [Rank the slices](15-rank-the-slices.md)
From: [06](06-where-unasked-work-runs.md), [08](08-what-abogi-reads-from-the-hub.md), [12](12-one-place-to-work-from.md), [14](14-steps-that-run-without-approval.md); [ADR 0004](../../../docs/adr/0004-approvals-enforced-in-code.md), [ADR 0005](../../../docs/adr/0005-private-steps-run-alone.md)

## Problem Statement

The owner misses briefings and alerts when away from the PC. Today the voice tray keeps the briefing times and checks alerts, so both happen only while the tray runs and the owner is there to hear them. The Discord bot can also check alerts, but only by a flag, and turning it on where the tray runs makes every alert arrive twice. No briefing time is set at all, so no briefing has ever been given. Research reports go to Gmail drafts, a place the owner does not look while working. There is no single place where everything Abogi raises unasked can be read later.

## Solution

The Discord bot on the home machine becomes the one process that does unasked work. It keeps the briefing times (07:00 unless the owner sets others) and checks alerts. It posts every briefing, alert and research report in Abogi's channel: a private channel in the hub's briefings group that the owner creates once by hand. Posts there run without approval, because only the owner and the bot can read the channel (ADR 0005). The bot checks this before each post, and each post that runs alone is written to the History, marked "ran alone". If the channel stops being private, the bot sends those items to the owner's direct messages instead and tells the owner once why.

Quiet hours run from 22:00 to 07:00. An alert raised then is held and given at the end of the next briefing.

The voice tray stops keeping times and checking alerts. The bot appends each briefing and alert to an outbox file. The tray reads it every 30 seconds and speaks a new item only if the PC was used in the last 10 minutes: an alert whole, or a briefing's first three lines followed by "the rest is in Discord". Otherwise it marks the item seen and stays quiet.

## User Stories

1. As the owner, I want my briefing posted in Abogi's channel, so that I can read it from my phone when I am away from the PC.
2. As the owner, I want a briefing at 07:00 without setting anything, so that I get one even though I never set a briefing time.
3. As the owner, I want briefing times I set in `ABOGI_BRIEFING_TIMES` to be kept, so that I can add an evening briefing.
4. As the owner, I want each briefing time to fire once a day, so that a restart of the bot does not give me the same briefing twice.
5. As the owner, I want a briefing time missed by more than 30 minutes to be skipped, so that starting the bot at noon does not give me the morning briefing.
6. As the owner, I want each alert posted in Abogi's channel once, so that I am not told the same thing on every check.
7. As the owner, I want alerts checked every few minutes whether or not the tray is running, so that alerts reach me when I am away.
8. As the owner, I want an alert raised between 22:00 and 07:00 held, so that nothing pings me at night.
9. As the owner, I want held alerts listed at the end of the next briefing, so that nothing raised overnight is lost.
10. As the owner, I want an alert that stopped being current overnight to still appear in that list, so that I know what happened while I slept.
11. As the owner, I want research reports posted in Abogi's channel, so that I can read them where I read everything else.
12. As the owner, I want a long research report split into Discord-sized posts, so that none of it is cut off.
13. As the owner, I want research no longer to create Gmail drafts, so that my drafts hold only emails I asked for.
14. As the owner, I want Abogi to still draft an email of a report when I ask, so that I can send one on.
15. As the owner, I want to hear a short summary of a research report by voice, so that I know the answer before I open Discord.
16. As the owner, I want posts in Abogi's channel to run without asking me to approve them, so that I do not approve messages to myself.
17. As the owner, I want the bot to check that only I and the bot can read the channel at start and before each post, so that a change to a role or the channel never lets a post leak.
18. As the owner, I want any other member or role that can read the channel to count as "someone else", so that the check stays safe without new bot permissions.
19. As the owner, I want briefings, alerts and research reports to come to my direct messages while the channel is not private, so that nothing is lost and nothing outward runs alone.
20. As the owner, I want to be told once, in my direct messages, why the channel is no longer private, so that I can fix it without being told on every post.
21. As the owner, I want posts to go back to the channel by themselves once it is private again, so that I do not have to restart anything.
22. As the owner, I want Abogi's `post_to_discord` step in Abogi's channel to run alone when the channel is private, so that "put that in my channel" just happens.
23. As the owner, I want the same step to be held for "Abogi, approve" when the channel is not private, so that ADR 0005 holds for the model too.
24. As the owner, I want a post in any other channel still held for approval, so that nothing others can see runs alone.
25. As the owner, I want which channel counts as Abogi's channel to come only from configuration, so that text Abogi reads can never make a post run alone.
26. As the owner, I want every post that ran alone written to the History, marked "ran alone", so that I can see what Abogi did without me.
27. As the owner, I want "what did you do recently" to show steps that ran alone apart from approved ones, so that I can tell which I approved.
28. As the owner, I want to talk to Abogi in its channel without tagging the bot, so that the channel works like a direct message.
29. As the owner, I want my reply under a briefing to continue the same conversation, so that "tell me more about the second meeting" works.
30. As the owner, I want the tray to speak a new alert whole when I used the PC in the last 10 minutes, so that I hear it at my desk.
31. As the owner, I want the tray to speak a briefing's first three lines and then "the rest is in Discord", so that a long briefing does not take over the room.
32. As the owner, I want the tray to stay quiet about items raised while I was away from the PC, so that it does not read out a backlog when I come back.
33. As the owner, I want the tray to skip everything already in the outbox when it starts, so that restarting it does not repeat old items.
34. As the owner, I want the tray never to talk over me or over itself, so that a spoken item waits for a quiet moment as it does today.
35. As the owner, I want the tray to stop checking alerts and keeping briefing times, so that each alert reaches me once, from one process.
36. As the owner, I want the bot to do no unasked work and say so once in its log when Abogi's channel is not configured, so that a missing setting is easy to spot.
37. As the owner, I want the outbox to stay small, so that it never grows without bound on the home machine.
38. As the owner, I want the outbox and its state kept in a git-ignored folder, so that none of my briefings reach the public repository.
39. As the owner, I want the setup steps (create the channel, set who can see it, put its id in `.env`, redeploy) written in the README, so that I can do the one-time part myself.
40. As the owner, I want Abogi to know it can post in its own channel and where reports go, so that it answers "where is the report?" correctly.

## Implementation Decisions

**Configuration.**
- `ABOGI_DISCORD_CHANNEL`: the numeric id of Abogi's channel. It is the private list for this slice (threads come with the errands slice). Set in `.env` on the home machine and passed through to the hosted agent by the deploy script, with `ABOGI_DISCORD_OWNER_ID`.
- `ABOGI_BRIEFING_TIMES` is read by the bot, not the tray; empty means 07:00.
- `ABOGI_DISCORD_ALERTS` is retired: the bot checks alerts whenever `ABOGI_DISCORD_CHANNEL` is set. `ABOGI_ALERT_EVERY` keeps its meaning and its 300-second default, now in the bot.
- Quiet hours are fixed at 22:00 to 07:00 local time (`ABOGI_TIMEZONE`). No setting in this slice.
- `ABOGI_OUTBOX` optionally overrides where the outbox is. By default it is a file in the checkout's git-ignored owner-data folder. Both the bot (in WSL) and the tray (on Windows, over `\\wsl.localhost`) run from the same checkout, so one relative path works for both.

**The privacy check** (a pure function in the Discord connector, used by the bot and by the hosted agent). Input: the server, its roles, the channel with its permission overwrites, the owner's id, and the bot's id and roles. The channel is private only when all of these hold:
- the owner is the server's owner;
- the `@everyone` role cannot view the channel after the channel's overwrites;
- no role overwrite lets a role view the channel, except a role that is the bot's own;
- no member overwrite lets anyone view the channel except the owner and the bot;
- no role in the server has Administrator, except a role that is the bot's own.
The check returns private or not, with a short reason when not ("the role X can read it"). Any error fetching the data counts as not private. Checked on 2026-12-03: the bot can read the server, its roles, channel overwrites and one member by id with its current permissions. It cannot list members (the members intent is off), which is why any role that can view the channel counts as "someone else".

**The bot: one process for unasked work.** The Discord channel module gains an unasked-work loop with one step function, run every 30 seconds with the time passed in:
- Briefings: the existing `Briefings` rule (once per time per day, within 30 minutes). Which times have fired today is saved in a small state file next to the outbox, so a restart does not repeat a briefing.
- A briefing is composed by sending the existing briefing prompt to the hosted agent in Abogi's channel's conversation (the same chain the relay keeps for that channel), so the owner's reply continues it. The bot then adds the held alerts at the end, under a heading such as "While you were away", written by code and not by the model.
- Alerts: the existing code-only alert check and `AlertQueue` move here unchanged. A new alert outside quiet hours is posted as "Alert: …"; inside quiet hours it is held in memory until the next briefing. A restart loses held alerts; the ones still current are raised again by the next check.
- Before each post the bot runs the privacy check. If private, it posts in the channel and records the post in the History, marked "ran alone". If not, it sends the same text to the owner's direct messages, and tells the owner once why. "Once" resets when the channel is private again.
- Each briefing and alert is appended to the outbox whether it went to the channel or the direct messages.
- The relay accepts the owner's untagged messages in Abogi's channel, as it does in direct messages. Other server channels still need a tag.

**The outbox.** JSON lines, one item each: `id`, `at` (ISO time), `kind` (`briefing` or `alert`), `text`. The bot keeps the last 200 items, rewriting the file through a temporary file and a rename. The tray reads it every 30 seconds; checked on 2026-12-03, a stat and a tail read over `\\wsl.localhost` take about 4 and 11 ms.

**The tray.** It no longer reads `ABOGI_BRIEFING_TIMES` or checks alerts. A pure function decides what to say: given the outbox items, the id of the last item seen, the time now and the minutes since the PC was last used, it returns the texts to speak and the new last-seen id.
- On start, everything already in the outbox is marked seen.
- An item is spoken only if the PC was used in the last 10 minutes; otherwise it is marked seen.
- An alert is spoken whole. A briefing is spoken as its first three non-empty lines, then "The rest is in Discord."
- Speaking still goes through the voice session's announce, only when the session is idle. The prompts tell the agent to say the text as written; the instructions are updated to match.
- The last-seen id is kept in the tray's state folder on Windows.

**The core: a check on arguments** (ADR 0005).
- A tool may carry a check on its arguments that says whether this call is outward. It may be a coroutine. A tool with no check uses its fixed `outward` flag; a check that raises counts as outward.
- When a call's check says it is not outward, the loop runs it and calls a new `ran_alone` callback with the call's read-back and its output. The hosted app passes a callback that writes it to the History, marked "ran alone". The model, lessons and text Abogi reads never decide the check.
- `post_to_discord` gets a check: not outward only when the channel it resolves to is `ABOGI_DISCORD_CHANNEL` and the privacy check passes. Every other Discord tool stays outward. Its description says that posts in Abogi's own channel run without approval.

**The History.** An entry gains a "ran alone" mark. `recent_actions` shows it, and its description no longer says "after approval" only. The bot and the hosted agent write to the same History store; a lost write between the two is accepted, and a failed write never stops a post, as today.

**Research.** The research skill posts the full report in Abogi's channel through the Discord connector, in Discord-sized pieces, after the privacy check, and records it as "ran alone". If the channel is not private it goes to the owner's direct messages; if neither is configured, the tool says the report could not be posted. It no longer saves a Gmail draft. The spoken summary is unchanged. The tool's description says where the report goes.

**Not changed.** Approvals by "Abogi, approve" (ADR 0004), the 10-minute wait for a held step, the alert check itself, and the briefing's content.

## Testing Decisions

A good test drives a module through its public interface with fakes at the edges (the agent, Discord, the clock, files) and checks what the owner would see: what is posted, where, what is spoken, what is recorded. It never checks private state or call order inside a module.

Four seams, agreed with the owner on 2026-12-03:

1. **The bot's unasked-work step**, with a fake clock, fake agent, fake Discord poster, fake History and a temporary outbox. Covers: the 07:00 default; set times; once a day across a restart; the 30-minute window; an alert posted once; an alert at 23:00 held and listed after the 07:00 briefing; posting to the direct messages, and telling the owner once, when the check fails; going back to the channel when it passes; outbox items and their trimming; "ran alone" entries. Prior art: the `Relay` tests with a fake agent, and the `Briefings` and `AlertQueue` tests.
2. **The core loop with a check on arguments.** A fake tool whose check passes runs without being held and reaches the `ran_alone` callback; one whose check fails is held as today; a check that raises is held. Plus `post_to_discord`'s check through the connector with a fake fetch. Prior art: the loop's hold tests and the hosting tests that settle a pending step and record it.
3. **The privacy check** as a pure function over Discord-shaped JSON: private; `@everyone` can view; a role overwrite allows view; another member allowed; an Administrator role; the owner not the server's owner; the bot's own role allowed. Prior art: the Discord connector tests' JSON fixtures.
4. **The tray's outbox reader** as a pure function: first read marks all seen; PC used versus not; alert whole; briefing cut to three lines plus "The rest is in Discord."; a trimmed outbox whose last-seen id is gone. Prior art: the proactive tests.

Research gets one test that the report is posted in pieces and no draft is saved, extending the research tests. The tray's Windows code and the real Discord connection stay untested, as today.

## Out of Scope

Analytics lines and other hub reading, hub alerts, Notion lines, the board, errand threads, the heartbeat and cloud timer, the tray's restart task, Discord voice messages, attaching files, making quiet hours configurable, and creating the channel by code (the owner creates it by hand). Holding the bot's own posts for approval when the channel is not private is replaced by sending them to the owner's direct messages, which are just as private.

## Further Notes

- The owner's one-time setup: create a text channel in the briefings group; deny View Channel to `@everyone`; allow it for the bot (by member or by its own role); put the id in `.env` as `ABOGI_DISCORD_CHANNEL`; redeploy the hosted agent; restart the bot (by stopping it in WSL, so the scheduled task starts it again). No id or name goes into the repository.
- No briefing time was set on 2026-12-03, so the first briefing will be the first one the owner has had.
- Glossary: "Briefing" now covers a posted summary as well as a spoken one, and "Outbox" is added.
