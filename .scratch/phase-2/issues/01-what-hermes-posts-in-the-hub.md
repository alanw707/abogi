# What Hermes posts in the hub

Type: task (HITL)
Status: resolved

## Question

The owner's Discord server already receives briefings, per-site analytics posts, health checks and inbox alerts from another agent (Hermes). Read a sample of each such channel and record: which channels are fed automatically, by what, how often, and in what shape. Needs the owner's go-ahead first: so far they have allowed channel names only, not message text. Details of the channels are in the git-ignored owner-day.md.

## Answer

Read on 2026-11-29: the latest 12 messages in each of the nine channels of the hub's briefings group. Every automatic post comes from one bot account, the owner's other agent, running scheduled jobs.

| Feed | Cadence | Shape | State |
|---|---|---|---|
| Morning brief | Daily, 05:00 | One long brief split over about three messages: weather, the day's calendar, markets and earnings, a trading checklist, product ideas | Running |
| Daily recap | Daily, 20:00 | Active priorities with task statuses read from a task tracker; it says itself that progress is unverified | Stopped in September |
| Site analytics, one channel per site (six) | Daily, at night | A summary per site; one store's feed adds paid orders, revenue and refunds | Four running, one stopped at the owner's request, one stopped in October and confirmed off |
| Health checks | A few times a week | The other agent's own restarts, watchdog alerts and recoveries | Running |

What this means for later tickets:

- The hub already carries a morning brief that includes the calendar, so Abogi's own briefing overlaps it.
- Analytics arrive as about six separate daily posts. Nothing joins them, compares days or says which site needs attention.
- Posts are prefixed with scheduler text and split across messages, so a reader must join a brief's parts.
- The recap shows a task tracker exists outside the hub (not yet connected to Abogi) and that verified progress was the missing piece.
- The owner steers the other agent by typing in these channels ("stop daily summary ...").
- Only the briefings group was read. The project channels and the loose channels (inbox alerts, drafts, leads) were not, and neither was anything older than the latest 12 messages.
- Reading nine channels twice in a row hit Discord's rate limit; a reader must pace itself.

Channel-level detail is in the git-ignored owner-day.md.
