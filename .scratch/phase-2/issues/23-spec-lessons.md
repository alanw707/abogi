# Spec: Lessons

Type: spec
Status: done
Label: done
Slice: 7 of [Rank the slices](15-rank-the-slices.md)
From: [13](13-learning-from-mistakes.md)

## Problem Statement

The owner corrects Abogi and the correction is gone the next day. Abogi can add a Profile line but never remove one, and nothing records how the owner wants a job done.

## Solution

A lessons record, grouped by job, in the Profile's store. Abogi saves a lesson when the owner says to ("from now on", "always", "never", "remember that"), or when the same correction comes a second time and the owner says yes to "Should I do that every time?". The general lessons ride on every turn, the briefing lessons on the briefing, and the rest are read by job. "What have you learned?" lists them; "forget that" removes the last thing saved, lesson or Profile line; "forget the one about" a topic removes that one. The first briefing of a week counts the lessons added in the last seven days.

## Facts checked (2026-12-04, read-only)

- The Profile is one Markdown document (`abogi-profile`) of `- fact` lines, added to every turn; `remember` appends a line.
- The briefing reaches the hosted agent as the marked prompt "(Abogi briefing) Give me my briefing.", so code can tell a briefing turn.
- A Key Vault secret keeps every version and holds at most 25 KB.

## Decisions (grilled with the owner, 2026-12-04, recommended answers taken)

1. **Jobs**: general, briefing, mail, calendar, research, projects, discord, github, errands; anything else is general.
2. **Reading**: every turn carries the general lessons and a one-line index of the others; a briefing turn also carries the briefing lessons; `read_lessons(job)` fetches a section, and the instructions say to read it before that job.
3. **Saving**: `save_lesson(job, rule, mistake)` runs alone (only the owner sees the record) and is recorded as ran alone; it answers "Noted for briefing: …". A rule about approval, asking first, limits or spending is refused in code and pointed at "Steps that run without approval".
4. **Contradictions and the limit**: `replaces` removes the old rule and names it; at 20 lessons in a job, saving is refused with the list.
5. **Forgetting**: `forget(about?)`: no topic removes the last lesson or Profile line saved; a topic with one match removes it and reads it back; several matches list them. It runs alone.
6. **Profile lines**: "What do you know about me?" lists them; `forget` covers them too.
7. **The weekly line**: the first briefing on or after Monday ends with "Learned this week: N lessons (ask me to read them)." when N is above 0.
8. **Format**: Markdown secret `abogi-lessons`: `## job` headings, lines `- 2026-12-04: rule (after: mistake)`, within 25,000 characters.

## Implementation Decisions

- `abogi.lessons` holds the format, the record over the Profile's store, the "last saved" note (secret `abogi-last-learned`, written by `save_lesson` and `remember`), the forgetting over both documents, and the tools; they join the Profile's tools.
- The hosted agent adds the lessons context after the Profile; the instructions gain a short "Corrections" part.
- The Discord bot's briefing reads the record through the History it already holds and keeps the week it last counted in the owner data folder.

## Testing Decisions

Pure tests with a dict store: the format round trip; saving, its reply, unknown jobs, the refusal of loosening rules, `replaces`, the limit; reading by job and the index; the briefing context; forgetting the last lesson, the last Profile line, by topic (one, several, none); listing; the weekly count and the line in the briefing, said once a week; through the loop, `save_lesson` and `forget` run alone.

## Out of Scope

Errand lessons in a session's opening message and project rules in instructions files (slice 9); opening an issue on Abogi's repository; raw evaluation cases; noticing a repeated correction in code.
