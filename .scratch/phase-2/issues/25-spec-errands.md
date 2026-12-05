# Spec: Errands

Type: spec
Status: done
Label: done
Slice: 9 of [Rank the slices](15-rank-the-slices.md)
From: [10](10-starting-work-on-a-project-by-name.md), [12](12-one-place-to-work-from.md), [14](14-steps-that-run-without-approval.md), [24](24-try-multica.md)

## Problem Statement

The owner starts and watches every coding session by hand. Abogi can report where a project stands but cannot put anyone to work on it.

## Solution

The owner names a project and a job; Abogi starts a Claude Code session it owns on the home machine, in a separate copy of the project on its own branch. The session works alone, asks in the errand's own thread when it needs the owner, and reports when done. Pushing the branch and opening a pull request is one step the owner approves, and in the thread that step waits a day.

## Facts checked (2026-12-05, read-only)

- `claude -p --output-format json` returns the result and a session id; `--resume <id>` continues it; with no API key in the environment it uses the plan login (ticket 04's research). Claude Code is installed in WSL on the home machine.
- The hosted agent cannot reach the home machine; the Discord bot runs there and shares the Profile's store with the agent.
- Held steps live in the hosted agent's memory, 10 minutes each.
- A git worktree shares its repository's config, so a dead push address set in a worktree would also stop the owner's own pushes.

## Decisions (grilled with the owner, 2026-12-05, recommended answers taken)

1. **Where**: the Discord bot runs errands. The hosted agent's tools write requests to the store (`abogi-errand-requests`); the bot checks every 30 seconds and writes the errand list back (`abogi-errands`): working, waiting on the owner, stopped, done. The list survives restarts.
2. **The session**: `claude -p` in a separate copy under `~/projects/.errands/<project>-<n>`, on branch `abogi/<job>`, `--permission-mode acceptEdits`, resumed by id. Deny rules block `git push`, `gh`, `ssh`, `scp`, `curl`, `wget`, `az`, `docker push` and publishing; the copy's push address is dead; no API key in its environment. A folder that is not a git repository gets no errand.
3. **Questions and finishing**: the session ends each turn with `QUESTION: …` or `DONE: …`. A question puts the errand in "waiting on you" and posts it in the thread; done posts the report and offers the pull request; neither, an error, or 30 minutes stops it with a report.
4. **Threads**: one thread per errand under Abogi's channel, runs alone. The owner's messages there are their own conversation with the errand named; approvals there count only there. The tray speaks questions, naming the project. A finished errand's thread is archived.
5. **Limits**: one errand per project, two at a time, 30 minutes a run. If the owner's own session in that folder was active in the last 15 minutes, Abogi asks first. The 07:00 briefing names errands waiting on the owner. "Stop work on" stops at once and keeps the branch. A failure is reported once and not retried.
6. **Push and pull request**: `open_pull_request(project)` is one outward step, read back as "Push branch X and open a pull request to main in Y", run by the bot with the machine's git and `gh`. In an errand thread it waits 24 hours; a restart loses it safely.
7. **The board**: a separate pull request.
8. **Clean-up**: a copy is removed when its branch is merged (checked daily) or the owner says to drop it; one unmerged after 14 days is named once in the briefing.
9. **Opening message**: the job, the project's Notebook entry and the errand lessons; Claude Code reads the project's own `CLAUDE.md`.
10. **Tool**: Claude Code only; Hermes is slice 11.

## Implementation Decisions

- **A local clone, not a worktree** (decision 2's "separate working copy"): `git clone --local` shares the objects but has its own config, so its push address can be dead without touching the owner's folder. The bot pushes to the real remote by URL when the owner approves.
- `abogi.errands` holds the errand list, requests, the agent's tools and the pure rules (limits, markers, the opening message). `abogi.errand_runner` is the bot's side: copies, sessions, threads, pushes and clean-up, behind small seams (`Shell`, `Claude`, `Threads`) so it is tested without git, Claude or Discord.
- The agent writes only requests and the bot only the list, so the two never write the same document, except that the agent prunes requests the list marks handled.
- A held step takes its own time to live; the bot marks a thread's turns "(In the errand thread for X.)", and the agent holds that turn's step for 24 hours.
- Errand runs are background tasks in the bot; a restart marks working errands stopped and says so once.

## Testing Decisions

Pure tests: requests and the list round-trip; the agent's tools (an unknown project, a laptop project, the limits, a held pull request and its read-back); markers; the opening message; the runner with fake seams (a start makes a copy, a branch and a dead push address, runs Claude with the deny rules and no API key, posts in a thread; a question waits; done offers the pull request; a stop; the 30-minute cap; the owner's own busy session; a restart; the pull request push; clean-up after a merge and the 14-day note); the 24-hour hold; the thread marker; the briefing line. Running real git, Claude or Discord is not tested.

## Out of Scope

The board (its own pull request); Codex; Hermes (slice 11); stage errands and the handoff (slice 10); attaching files.
