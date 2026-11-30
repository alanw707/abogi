# Where unasked work runs

Type: grilling
Status: resolved
Assignee: Alan Wang
Blocked by: 03

## Question

Which machines does the owner work on, which is always on, and what are the remote hosts their Claude sessions reach over SSH? Given that and the cost of scheduled runs on Foundry, where does each kind of unasked work run: in the cloud, on the always-on PC, or both?

## Answer

Resolved 2026-11-29 with the owner.

**The machines.** The owner has two: a desktop PC (Windows with WSL) that stays on, and a Linux laptop that runs Hermes and may be off when the owner travels. The PC is the **home machine** (see [GLOSSARY.md](../../../GLOSSARY.md)). A private network (Tailscale) joins the two, so the laptop is reachable from the home machine wherever it has internet. The "SSH hosts" in the owner's Claude sessions are the Windows desktop app reaching WSL on the home machine: their transcripts are already there. There is no rented host for agents and none will be added.

**Where each kind of unasked work runs.**

| Work | Where | Why |
|---|---|---|
| Mail and calendar alerts, briefings | Home machine | Free; the data comes from an API |
| Reading the hub | Home machine | Same |
| Work after a Zoom call | Home machine | Same |
| Watching coding sessions stored on the home machine | Home machine | The transcripts are files there (Windows and WSL stores) |
| Watching coding sessions stored on the laptop | Home machine, pulling read-only over the private network | Nothing new runs on the laptop |
| Noticing that unasked work has stopped | A cloud timer (under 2 US dollars a month) | The home machine cannot report its own death |

**Rules.**

- Work runs where its data lives. The home machine is the default; the cloud is used only where the home machine cannot be trusted.
- One process owns all unasked work: the Discord bot process on the home machine. The voice tray is a channel only and speaks what that process raises. How an alert is shared between voice and Discord is left to "What Abogi reads from the hub".
- That process writes a heartbeat every few minutes. The cloud timer posts to the hub when the heartbeat is older than 15 minutes and again when it returns, with no mention during quiet hours.
- When the laptop is off, Abogi says it is not reachable and when it was last seen. It does not guess.
- If the home machine fails while the owner travels, the owner is told and alerts and briefings stop until the owner returns. The laptop does not take over: a second place running unasked work would raise the same alert twice and keep two copies of state.
- Foundry Routines are not used for polling (11 to 18 US dollars a month at best, against under 2). Moving to them later would change only the trigger.

**Candidate slices this produces** (for "Rank the slices and choose the first"): move polling out of the tray so one process owns it; the heartbeat and cloud timer; reading the laptop's coding sessions over the private network.

**Not checked**: that the home machine can open an SSH connection to the laptop today, and what the hosted agent already costs each month.
