# Rank the slices and choose the first

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 06, 08, 10, 11, 12, 13, 14

## Question

List the candidate slices the resolved tickets produce, rank them by time saved against effort and risk, and choose the first. The map is done when that first slice is clear enough to hand to /to-spec.

## Answer

Resolved 2026-12-03 with the owner.

**The ranked slices.** The candidate slices from the resolved tickets, grouped into eleven and ordered by what each needs first. Slices 4, 5 and 7 have no order between them and may swap if one becomes more pressing.

| # | Slice | Needs | Effort | What the owner stops doing | From |
|---|---|---|---|---|---|
| 1 | **Abogi's channel** (below) | none | small to medium; most code exists | Missing briefings and alerts away from the PC | 06, 08, 12, 14 |
| 2 | **Heartbeat and cloud timer**, plus the tray's restart task | 1 | small | Finding out days later that the bot was down | 06, 12 |
| 3 | **Hub reader**: one analytics line per site in the briefing; alerts on drops and late posts | 1 | medium | Reading every analytics channel | 08 |
| 4 | **Notebook**: store, lookup, drafted project entries, show and list | none | medium | Telling Abogi where a project is | 07, 12 |
| 5 | **Notion connector**: read tasks, add one with approval | none; needs the owner's token | small to medium | Checking Notion separately | 07, 16 |
| 6 | **Project report by name**, and reading around a tag in a project channel | 4, 5 | small | Opening a project's channel and last session to see where it stands | 10, 12 |
| 7 | **Lessons**: the record read by job, saving, listing and forgetting, also for Profile lines | 1 | medium | Repeating the same correction | 13 |
| 8 | **Try Multica** as the errand runner (a task, not a build) | none | small | Nothing directly; it decides how 9 is built | map fog |
| 9 | **Errands**: a session on the home machine in its own working copy, the errand list, a thread each, the board, push and pull request as one step, the 24-hour wait | 1, 4, 8 | large | Starting and checking coding sessions | 10, 12, 14 |
| 10 | **The mix-set handoff**: the watcher, stage errands, release gates in the briefing | 9 | medium | Copying the handoff path between sessions | 11 |
| 11 | **Errands through Hermes** for projects on the laptop | 9 | small | Writing to Hermes | 10 |

Small add-ons for any time: Discord voice messages as a spoken turn, attaching files, opening an issue on Abogi's own repository, saving corrections as raw evaluation cases.

**The first slice: Abogi's channel.**

- **One process.** The Discord bot is the only process that keeps briefing times and checks alerts. The tray stops doing both.
- **Where things post.** The bot posts every briefing, alert and research report in Abogi's private channel in the hub's briefings group. Research reports stop going to Gmail drafts; Abogi drafts an email only when asked.
- **The channel.** The owner creates it once by hand, readable only by the owner and the bot, and its id goes in `.env`. The bot needs no new permissions in the server.
- **Running alone.** Posts there run without approval, by the check on arguments in [ADR 0005](../../../docs/adr/0005-private-steps-run-alone.md). The bot checks the channel is still private at every start and before each such post; if anyone else can read it, posts are held for approval and the owner is told once. Each post that runs alone is written to the History, marked "ran alone".
- **Quiet hours.** 22:00 to 07:00. Alerts raised then are held and given in the next briefing.
- **Briefing times.** `ABOGI_BRIEFING_TIMES` is read by the bot instead of the tray, with 07:00 as its default. Times the owner has already set stay.
- **The tray.** The bot appends each briefing and alert to an outbox file in WSL. The tray reads it every 30 seconds. If the PC was used in the last 10 minutes it speaks the item: an alert whole, a briefing's first three lines followed by "the rest is in Discord". Otherwise it marks the item seen and stays quiet.
- **Not in it**: analytics lines, Notion lines, hub alerts, the board, threads, the heartbeat.

**After the map.** Only slice 1 goes to `/to-spec` now. Each later slice is specified when it comes up, so it can use what the earlier ones taught. Multica is tried just before errands are specified: the agent installs it on the home machine and runs one real errand on one project, writes down what it saves and what it costs to keep running, and the owner decides whether to adopt it.

**Not checked**: that the bot's Discord permissions let it read who can see a channel; that Windows can read the WSL outbox file every 30 seconds without a cost the tray notices; the briefing times the owner has set today.
