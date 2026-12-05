# Try Multica as the errand runner

Type: task
Status: resolved
Slice: 8 of [Rank the slices](15-rank-the-slices.md)

## Question

Should errands run on Multica, a self-hostable task board whose daemon runs coding agents on the owner's machines, or should Abogi run them itself?

## Answer

Resolved 2026-12-05 with the owner, without the trial: **do not adopt Multica; errands are built into Abogi** (slice 9).

- Multica's own README says that one developer running a few agents side by side is better served by a local worktree manager; it is built for teams sharing agents.
- Self-hosting it means a Go backend, a web app and PostgreSQL in Docker, a second sign-in, and telemetry to switch off, all standing between Abogi and one Claude Code session.
- Its board, review gates and inbox would be a second place to look beside Abogi's channel, approvals and Notion tasks.
- Abogi already holds most of what an errand needs: the Notebook for folders, the session logs, the approval code and a private channel.

Facts read on 2026-12-05 from the repository's README, `SELF_HOSTING.md` and `CLI_AND_DAEMON.md`. Nothing was installed.
