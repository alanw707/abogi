# Phase 2: gaps between Abogi today and the plan

Written 2026-11-29. All eight build steps in [README.md](../../README.md) are done. This file lists what the original design session (2026-11-10) agreed but was never built, what the Discord channel cannot do, and the wider gaps toward a full personal assistant. It is input for planning, not a decision.

## Agreed in the original plan, never built

| Item | Agreed | Today |
|---|---|---|
| Foundry Routines | Poll connectors every 10–15 minutes with a small model, independent of the PC | Alerts run only while the tray or the Discord bot runs on the owner's PC |
| Self-initiated preparation | Abogi prepares for what is coming without being asked | Fixed briefing times and two alert types (meeting soon, mail from listed senders) |
| Quiet hours | No interruptions in set hours | None |
| Briefings and alerts on Discord | Both, plus an emailed copy of the morning briefing | `ABOGI_DISCORD_ALERTS` exists but is not turned on; briefings are voice only |
| Research reports on Discord | Full report sent to Discord | Reports go to Gmail drafts |
| Evaluations | 10–20 cases per skill with Foundry evaluations, also used to choose models | None |
| Coding skill | Clone the repo, run tests in the sandbox, open a pull request | Hands issues to Copilot's coding agent |
| Foundry IQ | Search over the owner's documents ("later") | Not started |

## Discord limits (not in the original plan)

- No images, files or voice notes, in or out.
- No slash commands.
- When tagged in a channel, it does not read that channel's recent messages.
- No threads.

## Proposed "Discord bundle" (not started)

1. Alerts on Discord.
2. Briefings on Discord, plus the emailed morning copy.
3. Research reports on Discord.
4. Quiet hours (for example `ABOGI_QUIET_HOURS=22:00-07:00`), in `src/abogi/channels/proactive.py`.

Decided in "What Abogi reads from the hub": Discord always, and the tray as well when the owner is at the PC. The options were:

- **Away-aware**: Discord only when the tray is not running or the owner is idle (suggested).
- **Both always**: every alert on both.
- **Discord only**: the tray stops alerting.

## Wider gaps toward a full personal assistant

- **Reach**: Abogi connects to Gmail, Google Calendar, GitHub, Discord and the web. Every other tool the owner uses daily is out of reach.
- **Memory**: a short profile and a history of approved steps. Nothing about people, projects, or tasks owed by or to the owner.
- **Initiative**: it acts unasked only at briefing times and for two alert types, and only while the PC runs.
- **Hands**: it can act only through an API. No browser or desktop control; it reads coding sessions but cannot start or steer one.
- **Trust**: every outward step waits for "Abogi, approve" ([ADR 0004](../../docs/adr/0004-approvals-enforced-in-code.md)). There is no class of step it may run alone, and no evaluations to justify one.

## Operations

- The Discord bot was down 25–29 November 2026 after its launcher loop was closed. The scheduled task now restarts it within 5 minutes; that restart path has not been seen working after a real failure.
- The voice tray has no such task: it stays down until the owner starts it.
