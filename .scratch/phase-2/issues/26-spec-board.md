# Spec: the board (slice 9, its own pull request)

Decided with slice 9's grilling ("One place to work from") and left out of [Errands](25-spec-errands.md) to keep that pull request reviewable.

## What it is

One message at the top of Abogi's channel, posted once, pinned, and edited in place. Sections, in order:

1. **Waiting on you**: steps held for "Abogi, approve" (still within their wait) and errand questions, each with a link to its thread.
2. **Errands**: every errand not cleared, with its state and thread.
3. **Alerts today**: alerts the outbox shows were raised today.
4. **Notion: due today**: open tasks due today or overdue.

Calendar, mail and markets stay in the briefing.

## How

- The bot owns it (`abogi.channels.board`), on its own 30-second loop. It edits only when the text (not just the time) changed, at most once a minute. An edit pings no one, so it also updates in quiet hours. Mentions are off.
- It goes up only while the channel is private (ADR 0005); otherwise it waits.
- The message id lives in owner data (`history/board.json`). When the edit fails (the message was deleted), a new one is posted and pinned.
- Held steps live in the hosted agent's memory, which the bot cannot see: the agent writes them to the Profile's store (`abogi-held`) when it holds or settles one, and the board reads that. Bot and agent must share one store, as for errands.
- Too long for one message: sections are cut with "…and N more" and the log says once that a page is due. That is the trigger for a page, not a guess.
- `ABOGI_BOARD=off` turns it off.

## Not in it

A web page; reactions or buttons on the board; calendar, mail and markets.
