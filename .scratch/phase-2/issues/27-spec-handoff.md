# Spec: the handoff between stages (slice 10)

From ["The mix-set handoff"](11-the-mix-set-handoff.md), built on [Errands](25-spec-errands.md). Decided with the owner on 2026-12-04 (all recommended answers).

## Decisions

1. **Where handoffs appear.** A project's notebook entry gets `Handoff: <folder>` (where its handoff documents appear) and `Hands to: <project>`. The bot looks every 30 seconds for `HANDOFF*.md` in that folder or one level below (a folder per release). The release is the folder's name. Documents already there when watching starts are marked seen, not offered.
2. **The offer.** A new document is offered once: posted in Abogi's channel, spoken by the tray (outside quiet hours), listed on the board under "Waiting on you" and in "what are you working on?". The owner's "start it" calls `start_handoff`, which runs alone (ADR 0005). Abogi never starts a stage unasked.
3. **What runs a stage.** The receiving project's `Tool:` (`codex` or Claude by default). Codex runs as `codex exec --json` with `sandbox_mode="workspace-write"` (writes only in the folder, no network, so no push) and `approval_policy="never"`, then `codex exec resume <id>` for later turns. No API key is passed. After the first turn Abogi posts the command to open the session yourself; only one of you should talk to it at a time.
4. **In place.** `Workspace: in place` on the receiving project makes its errands work in the project's own folder, on its current branch: its assets are not in git. Abogi never removes that folder, and "open the pull request" refuses: the commits are there for the owner to push.
5. **Where a release stands.** A `STATUS.md` the stage keeps in a folder named after the release, with `Stage:`, `Next gate:`, `Gate date:` and `Done:` lines. Missing or unreadable: "I can't tell".
6. **Reporting.** The opening message is the handoff document itself, with the errand fences, the STATUS.md format, and: stop with QUESTION at each gate the handoff lists, never set or raise a spend cap, start long renders in the background and end the turn. Each run keeps the 30-minute cap.
7. **Gates.** The 07:00 briefing and the board name each stage's next gate with the days left before its date; a gate past its date with no change says the stage may have failed.
8. **Limits.** A stage is an errand: one per project, two at a time. So one release's stage runs at a time in a receiving project, which is also the one-render-at-a-time rule for stages Abogi owns; a second release stays on offer until the first stops or finishes.

## Not in it

Images in Discord; a render lock shared with the owner's own sessions; what Codex runs cost against the plan; holding Abogi's messages while the owner has the Codex session open (`owner_activity` reads Claude's logs only).

## Not checked

That `codex exec` with the handoff alone does the stage as well as the long session; the exact Codex event names on every version (read in `codex_result`, checked against 0.163's help, not a live run).
