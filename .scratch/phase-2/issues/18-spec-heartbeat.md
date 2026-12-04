# Spec: Heartbeat and cloud timer, plus the tray's restart task

Type: spec
Status: done
Label: done
Slice: 2 of [Rank the slices](15-rank-the-slices.md)
From: [03](03-scheduled-runs-on-foundry.md), [06](06-where-unasked-work-runs.md), [12](12-one-place-to-work-from.md); [slice 1](17-spec-abogis-channel.md)

## Problem Statement

Since slice 1, the Discord bot on the home machine is the one process that raises briefings and alerts. If it stops, or the home machine is off, nothing says so: the owner finds out when a briefing does not come, maybe days later. The voice tray starts only when the owner starts it by hand, and does not come back after a crash.

## Solution

The bot calls a small cloud function every 5 minutes (the **heartbeat**). A timer in the same function app checks every 5 minutes. When the bot has not checked in for 15 minutes, the cloud sends the owner one Discord direct message, through Discord's API with the bot's own token, saying when it last checked in. When it checks in again, the cloud sends one more message saying it is back. Nothing else is sent until that changes again. The tray gets a scheduled task, like the bot's, that starts it at sign-in and restarts it after a crash, but not after the owner chooses Quit.

## Decisions (grilled with the owner, 2026-12-04, recommended answers taken)

1. **Where the heartbeat goes**: an HTTP call to a small Azure Function on a pay-per-use plan, which keeps the last time it heard from the bot (near 0 US dollars a month, under the 2 dollars "Where unasked work runs" allowed).
2. **When the bot counts as stopped**: no heartbeat for 15 minutes, checked every 5 minutes.
3. **How the owner is told**: one Discord direct message when it stops, and one when it is back, sent from the cloud with the bot token kept in Key Vault. This replaces "posts to the hub" in "Where unasked work runs": a DM reaches the owner's phone and is private.
4. **The tray's restart task**: yes, `-Install` and `-Remove` on `scripts/abogi-tray.ps1`, as the bot's script does. It restarts the tray 30 seconds after a crash; a Quit (exit code 0) ends it until the next sign-in.
5. **What the heartbeat covers**: the bot only. The tray matters only while the owner is at the PC, and its task restarts it.
6. **Quiet hours**: the "stopped" and "back" messages are sent at once, even at night. Quiet hours are the bot's rule, and the bot is what is down. This replaces "with no mention during quiet hours" in "Where unasked work runs"; the owner's Discord notification settings decide whether the phone rings.

## Implementation Decisions

- **The watch logic** is pure code in `abogi.watch`, with no imports from the rest of Abogi, so the cloud function can carry a copy: `beat(state, now)` and `check(state, now)` each return the new state and the message to send, if any. The state is `{"last": ISO time or null, "down": bool}`. Times in messages are said in the owner's time zone, 12-hour.
- **The cloud function** is `cloud/watch/function_app.py` (Azure Functions, Python): an HTTP route `heartbeat` (function key required) and a timer every 5 minutes. It keeps the state in one blob in the function app's own storage account, and reads the bot token from Key Vault with the app's managed identity (`Key Vault Secrets User` on that vault). It sends a DM by opening the owner's DM channel and posting, with no mentions.
- **Deploying it** is `scripts/deploy-watch.sh`, run by the owner in WSL with `az login`: it creates a storage account and a Flex Consumption function app in an existing resource group, gives the app's identity read access to the vault's secrets, sets the owner id, time zone, vault and secret name, deploys the code with the watch logic copied in, and writes the heartbeat URL (with its key) into `.env` as `ABOGI_HEARTBEAT_URL`. The URL is never printed.
- **The bot** posts to `ABOGI_HEARTBEAT_URL` every 5 minutes from its event loop, so a hung loop also stops the heartbeat. Without the setting it sends none and says so once in its log. A failed call is logged once until one succeeds.
- **The tray's task** is "Abogi Tray": at sign-in, run interactively (it needs the desktop, the microphone and the tray), hidden window. The first sign-in to Azure (device code) must be done by running the script by hand once.

## Testing Decisions

- The watch logic as pure functions: no message before the first heartbeat; nothing at 14 minutes; one "stopped" message after 15 minutes and none on the next checks; one "back" message on the next heartbeat; times in the owner's zone.
- The bot's heartbeat at its step seam with a fake clock and a fake sender: every 5 minutes, not every step; a failure logged once; nothing when not configured.
- The cloud function's Azure bindings, the deploy script and the PowerShell task are not tested here, as with the other scripts. They are checked by running them on the owner's machine.

## Out of Scope

A second machine taking over unasked work; watching the tray or the hosted agent; alerting on Hermes (slice 3 covers late posts); anything sent to the hub.
