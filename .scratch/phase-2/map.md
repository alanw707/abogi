# Map: Abogi phase 2

Label: wayfinder:map

## Destination

A ranked list of slices that turn Abogi from a working base into the owner's daily assistant, with the first slice clear enough to hand to `/to-spec`. The map covers the owner's own business, client projects, the YouTube channel, personal admin and learning.

## Notes

- **Read first**: [README.md](../../README.md), [GLOSSARY.md](../../GLOSSARY.md), [docs/adr/](../../docs/adr/), [gaps.md](gaps.md). The owner's own day (projects, channels, machines) is in `owner-day.md` beside this file; it is git-ignored because this repository is public.
- **No owner data in tickets or this map.** Name kinds of thing ("a client site", "the project hub"), never the owner's clients, channels or ids.
- **Skills**: grilling and domain-modeling for every grilling ticket; research for research tickets.
- **Research findings** go in `research/NN-<slug>.md` on the current branch, not on a throwaway branch: the Discord bot runs from this working copy, so switching branches here would change what is running.
- **Limits**: one owner; about 50 US dollars a month on Azure as a ceiling; no moving money; no systems an employer owns; approvals stay enforced in code ([ADR 0004](../../docs/adr/0004-approvals-enforced-in-code.md)).
- **Standing choices**: Hermes (the owner's other agent) stays and Abogi reads its output. The owner expects this to improve step by step, not arrive in one build.
- **Main finding so far**: the owner's day runs through a Discord hub, analytics for client sites, and coding sessions in Claude and Codex. Abogi's connectors (mail, calendar, GitHub) reach neither of the last two, and it reads the hub only when asked. (Zoom was listed here at first; that was a voice-input mix-up, see "Out of scope".)

## Decisions so far

<!-- one line per resolved ticket: gist, then the link -->

- [What Hermes posts in the hub](issues/01-what-hermes-posts-in-the-hub.md): one bot posts a daily morning brief (with calendar and markets), a nightly analytics summary per site and its own health checks; nothing joins the analytics or says which site needs attention, and the daily recap stopped in September.
- [What Zoom lets Abogi read](issues/02-what-zoom-lets-abogi-read.md): for calls the owner hosts on a paid plan, the AI summary, transcript and participants are readable if switched on before the call; for calls the owner only attends there is no API route.
- [Scheduled runs on Foundry](issues/03-scheduled-runs-on-foundry.md): Routines exist, but the idle timeout decides the cost: about 45 to 72 dollars a month at the default, 11 to 18 with a 2-minute timeout; Azure timers are nearly free but only replace the trigger.
- [Starting and steering coding sessions](issues/04-starting-and-steering-coding-sessions.md): an outside program can start, resume and read sessions it owns in both Claude and Codex on the subscription login; reaching a session live in a desktop app is not supported, and Windows and WSL keep separate stores.
- [Following one very long session](issues/05-following-one-very-long-session.md): file size is no obstacle, but the digest misses the owner's last request about 93% of the time on a goal-driven session and cannot tell "asked a question" from "finished".
- [Where unasked work runs](issues/06-where-unasked-work-runs.md): on the home machine (the always-on PC), in one process; the laptop's projects are reached through their Discord channels; the cloud holds only a timer that notices when that process has stopped. No Foundry Routines for polling, no rented host.
- [What the notebook holds](issues/07-what-the-notebook-holds.md): people and projects only, kept beside the Profile and looked up by name; Abogi drafts project entries from the project folders for the owner to confirm. What is owed lives in Notion as tasks, which Abogi reads and may add with approval.
- [What Notion lets Abogi read and add](issues/16-what-notion-lets-abogi-read-and-add.md): the REST API reads, filters and adds tasks with a token the owner shares only the task database with; Notion's hosted MCP server needs a browser sign-in at least every 180 days below the Business plan.
- [What Abogi reads from the hub](issues/08-what-abogi-reads-from-the-hub.md): the briefings group only; a 07:00 briefing that adds what Hermes's brief lacks, alerts when a site's numbers drop or an expected post is late, all in Abogi's own channel and spoken by the tray when the owner is at the PC; quiet hours 22:00 to 07:00.
- [Starting work on a project by name](issues/10-starting-work-on-a-project-by-name.md): Abogi reports where the project stands and, given a clear resume point, starts an errand: a session it owns on the home machine, on its own branch in a separate working copy, returning only for input or approval; projects on the laptop get an approved message to Hermes.
- [The mix-set handoff](issues/11-the-mix-set-handoff.md): planning stays the owner's; Abogi watches for the handoff document, offers to start the next stage as a new session it owns in the receiving project's folder, and follows each release's gates and deadlines from the status files. One errand per stage, joined by a handoff.
- [One place to work from](issues/12-one-place-to-work-from.md): Discord, in Abogi's own channel, with voice as the same conversation by speech; a pinned board shows what waits on the owner, errands, alerts and tasks due; each errand has its own thread, and an approval covers only the step read back where it is typed. No page for now.
- [Learning from mistakes](issues/13-learning-from-mistakes.md): a correction goes to the Profile, a Notebook entry, a lesson or an issue on Abogi's repository, by what it is about; lessons are kept by job, written only when the owner says so or corrects the same thing twice, and listed or forgotten by asking. A lesson never loosens an approval.
- [Steps that run without approval](issues/14-steps-that-run-without-approval.md): an errand's own work and steps only the owner can see (Abogi's own channel, its threads, the board) run alone, checked in code against a configured list; every step others can see stays approved this phase, and push with pull request is one step. Recorded in ADR 0005.
- [Rank the slices and choose the first](issues/15-rank-the-slices.md): eleven slices, ranked; the first is **Abogi's channel** (the bot alone raises briefings and alerts, posts them in Abogi's private channel with quiet hours, and the tray speaks them from an outbox when the owner is at the PC). Only that slice goes to `/to-spec` now.

## Status

Done 2026-12-03: every ticket is resolved or out of scope, and the destination is reached. The ranked list and the first slice are in [Rank the slices and choose the first](issues/15-rank-the-slices.md). Next: `/to-spec` for "Abogi's channel". The fog below stays as the starting point for later efforts.

Built so far: slice 1, [Abogi's channel](issues/17-spec-abogis-channel.md); slice 2, [Heartbeat and cloud timer](issues/18-spec-heartbeat.md), which tells the owner by DM, at once, instead of posting in the hub after quiet hours; slice 3, [Hub reader](issues/19-spec-hub-reader.md), without the store-orders alert (the posts hold no orders); slice 4, [Notebook](issues/20-spec-notebook.md); slice 5, [Notion connector](issues/21-spec-notion.md); slice 6, [Project report by name](issues/22-spec-project-report.md); slice 7, [Lessons](issues/23-spec-lessons.md); slice 8 decided [not to adopt Multica](issues/24-try-multica.md); slice 9, [Errands](issues/25-spec-errands.md) and [the board](issues/26-spec-board.md); slice 10, [the handoff between stages](issues/27-spec-handoff.md); slice 11, [errands through Hermes](issues/28-spec-hermes-errands.md). Every ranked slice is built.

## Not yet specified

- **Hands without an API**: driving a browser or the desktop. "Starting work on a project by name" did not need it: Abogi says where to go and opens nothing. "The mix-set handoff" did not need it either: sessions Abogi owns and files on the home machine were enough. Nothing on the map asks for it now; it returns only if a later slice does.
- **Errands beyond code**: an errand is so far a coding session or a message to Hermes. Whether research, a client report or a call follow-up is also an errand, with the same list and limits, is not yet clear.
- **Build or borrow the errand runner**: [Multica](https://github.com/multica-ai/multica) is a self-hostable task board whose daemon runs Claude Code, Codex and Hermes on the owner's own machines, with a run log, steering of a running session, retries, and a CLI Abogi could drive. Try it before errands are specified. Not yet clear: whether it suits one owner (its own README doubts it), what a Postgres-backed service costs the home machine in upkeep, and how its issues and review gates sit beside Notion tasks and Abogi's approvals. It has no Discord channel, so Abogi would stay the only front.
- **Phone calls for the owner**: Abogi placing a phone call itself, for example to book a table. The owner raised it as a "maybe" when "After a Zoom call" was closed. Not yet clear: which errands it covers, what the other side is told about who is calling, how one approval covers a whole spoken conversation, and what a call costs against the Azure ceiling.
- **More reach**: tools beyond the hub and coding sessions (analytics read directly, social drafts, lead sources, personal admin). The hub's loose channels (inbox alerts, leads, drafts) were never sampled: reading them may show some of this already arrives in Discord.
- **Reports to clients**: sending a client a report on their site's analytics. An outward step with its own shape (which client, how often, what they see); "What Abogi reads from the hub" covers only the owner knowing.
- **Evaluations**: the cases per skill and how they choose models. "Steps that run without approval" set the bar for an outward step to run alone: at least 20 cases, including text that tries to trigger it, none running the wrong step, then two weeks of recording what it would have run. "Learning from mistakes" keeps each correction privately as a raw case to build them from.
- **The owner's documents**: search over them (Foundry IQ in the original plan).
- **Abogi's own coding skill**: clone, test and open a pull request itself, in place of handing issues to Copilot.
- **A page for seeing**: "One place to work from" set it aside. It returns if the board outgrows one Discord message, or the owner keeps asking for a view Discord cannot show. Not yet clear: where it would be hosted, how the owner signs in, and how it is reached from the phone.

## Out of scope

- Moving money or trading.
- Any system an employer owns.
- Replacing Hermes.
- [After a Zoom call](issues/09-after-a-zoom-call.md): notes, tasks and a drafted follow-up after a call. The owner has no Zoom account and no plan to have calls followed up for now.
