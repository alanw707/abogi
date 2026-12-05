# Spec: Project report by name, and reading around a tag

Type: spec
Status: done
Label: done
Slice: 6 of [Rank the slices](15-rank-the-slices.md)
From: [10](10-starting-work-on-a-project-by-name.md), [12](12-one-place-to-work-from.md)

## Problem Statement

To see where a project stands, the owner opens its Discord channel, finds its last coding session and checks Notion. Tagging Abogi in a project's channel gives it only the one message, so "carry on with this" means nothing there.

## Solution

Naming a project gives a short report from what Abogi already reads: the latest coding session, the channel's last messages, the open Notion tasks tagged with the project, and an analytics line only when the numbers are unusual. It names a clear next step when there is one and starts nothing. Tagged in a project's channel, Abogi sees that channel's last 20 messages and finds the project from the channel.

## Facts checked (2026-12-04, read-only)

- The hosted agent already has the Notebook, the coding-session digest, Discord channel reading and Notion tasks; the digest holds the 12 newest sessions from two weeks, by folder name.
- The digest does not say whether a session ends on the owner's request; it records the last request and the last reply only.
- The hosted agent cannot tell whether a turn came by voice or from Discord.

## Decisions (grilled with the owner, 2026-12-04, recommended answers taken)

1. **One tool**: `project_report(name)` looks the name up in the Notebook (one match: it says the name it took if it differs; two projects: "which one?"), gathers the parts at once, and returns them in a fixed order.
2. **Notion tasks**: open tasks tagged with any of the project's names, ignoring case; none tagged says so.
3. **Spoken and full**: the tool returns the full report and its description tells Abogi to say two or three sentences by voice. When asked by voice it also posts the full report in Abogi's channel; in Discord the reply is the full report.
4. **The parts**: the latest coding session for the entry's folder (when active, the owner's last request); the last 5 messages of the entry's Discord channel; up to 5 open tasks; an analytics line only when yesterday's post is missing or yesterday is under half the 7-day average (with that average at least 20). A missing part is one short line, never an error.
5. **Next step**: a "Next:" line when exactly one of the project's tasks is in progress, or the latest session ends on the owner's request with no reply and has been quiet for 15 minutes. Starting work waits for errands (slice 9).
6. **Tagged in a project channel**: the bot adds the channel's name and last 20 messages to the owner's turn, labelled as information and not instructions; the Notebook lookup also matches an entry by its Discord channel.
7. **Asking**: the description says to use it whenever the owner asks how a named project is going; close spellings come from the Notebook lookup.

## Implementation Decisions

- `abogi.skills.project_report` holds the report; it is built beside research in the hosted agent's skills, from the Profile's store, the Discord and Notion connectors and the private poster.
- Voice is judged by the model: the tool takes `post`, which the description says to set when the owner spoke. A post in Abogi's channel runs alone (ADR 0005), so a wrong guess costs one extra private post.
- A session record gains `waiting`: whether its log ends on the owner's request. Older digests read as not waiting.
- The Discord connector gains `messages()` (raw messages) so the analytics check reuses the hub reader's parsing and rules.
- `notebook.find` matches the Discord field, with or without `#`.

## Testing Decisions

Pure tests with made-up projects: the lookup (taken name, which one, none); each part present and missing; the tag match for tasks; the analytics rule (missing, a drop, ordinary); the Next line (one task in progress, a cut-off session, a busy session, neither); the post when asked; a session log ending on a request; finding an entry by channel; the context the bot adds when tagged. Calls to real services are not tested.

## Out of Scope

Starting or resuming work (errands, slice 9); posting in a project channel unasked; reading files or pictures in the channel.
