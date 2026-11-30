# Following one very long session

Research for [issue 05](../issues/05-following-one-very-long-session.md). Measured on 2026-11-29 against the live transcript (3,542,301,676 bytes, 175,002 lines, 78 days old). Only record types, keys, sizes and timings were printed; no session text was read out.

## Answer

`sessions.py` already reads only the first line and the last 400 KB of each file, and picks sessions by modified time, so the 3.5 GB session is included and costs 0.02 s and under 2 MB. Size is not the problem. Coverage is: the session is driven by a goal and by automation, so the owner's last typed request sits a median of 21 MB before the end of a turn (worst case 172 MB), and a 400 KB tail misses it 93% of the time. The last reply and the waiting state are cheap: the final `task_complete` record holds the reply text, and the last lifecycle record says idle or working. For the request, walk backward in 1 MB chunks reading only each line's first 400 bytes until an owner message is found (1.5 s worst case, 2 MB), then remember it and read only new bytes on later runs.

## 1. How sessions are found and read today

Source: `src/abogi/sessions.py`.

- **Where it looks** (`session_dirs`, lines 143-147): `~/.claude/projects`, `~/.codex/sessions`, plus folders in `ABOGI_SESSION_DIRS`. `~` is the home of the process that runs it.
- **Who runs it**: the tray calls `sessions.share` every 300 s (`src/abogi/channels/tray.py` lines 528-544), only with `ABOGI_SESSIONS=on` (line 719). The tray is started with Windows `uv` (`scripts/abogi-tray.ps1` line 14), so its home is the Windows profile and the Windows-side Codex folder is a default folder. Run from WSL (`python -m abogi.sessions preview`), the Windows folder is read only if `ABOGI_SESSION_DIRS` lists it (not checked: `.env` was not read).
- **What counts as recent** (`recent_sessions`, lines 150-175): every `*.jsonl` under those folders (not under `subagents`), kept if its **modified time** is within `MAX_AGE` = 14 days (line 39), sorted newest first, first 12 kept. The start date in the path and file name is never used. The long session was modified minutes before the measurement and ranked second of all sessions, so it is included.
- **How much of a file is read** (`_lines`, lines 85-94): the first line (up to 2 MB) and the last `TAIL_BYTES` = 400,000 bytes (line 40). The first piece of the tail is dropped as a partial record. Never the whole file. A test covers this (`tests/test_sessions.py` lines 85-91).
- **What is taken from a Codex file** (`read_session`, lines 105-140): `cwd` from the first record (`session_meta`) or a later `turn_context`; then every `response_item` whose payload type is `message`: role `user` passing `_from_owner` (lines 79-82, text not starting with `<` and a few other prefixes) becomes "asked", role `assistant` becomes "said". "Active" is the file's modified time (line 132). Codex sessions get no title.
- **No waiting state exists**: `Session` (lines 51-58) has tool, project, title, active, asked, said. `task_started` and `task_complete` records are skipped.
- If the tail holds neither an owner message nor a reply, `read_session` returns `None` (lines 130-131) and the session is left out of the digest without notice.

## 2. What happens with the 3.5 GB file

Measured from WSL reading the Windows disk (through `/mnt/c`); the tray reads the same file natively, which should not be slower.

| What | Time | Peak memory |
|---|---|---|
| `read_session` on the long file (current code) | 0.018 s | 1.6 MB (tracemalloc) |
| `recent_sessions` over both Windows folders (37 files, 4.5 GB in total) | 1.4 s | 1.8 MB |
| `uv run --env-file .env python -m abogi.sessions preview` from WSL, whole command | 1.4 s | not measured |
| Reading the last 4 MB and parsing every record | 0.08 s | not measured |
| Streaming the whole file line by line (for comparison only) | 24 s, 147 MB/s | 139 MB resident |

The first line is 18,648 bytes, well inside the 2 MB limit, so `session_meta` and the folder are always found.

What the 400 KB tail misses. The file was indexed once (offset, length and type of every line), then the current rule was replayed as if the file ended after each record:

| Tail size | No owner request, at end of a turn | No reply, at end of a turn | No reply, at any record | No complete record at all |
|---|---|---|---|---|
| 400 KB (today) | 92.7% | 1.5% | 17.0% | 0.4% |
| 1 MB | 88.8% | 0.9% | 10.3% | 0.4% |
| 4 MB | 76.5% | 0.2% | 4.2% | 0.1% |
| 16 MB | 56.0% | 0.0% | 0.3% | 0.0% |
| 64 MB | 12.7% | 0.0% | 0.0% | 0.0% |
| 256 MB | 0.0% | 0.0% | 0.0% | 0.0% |

For the most recent fifth of the file the request column is worse (95.5% at 400 KB, 90.6% at 4 MB, 20.7% at 64 MB). At the moment of measurement the owner had typed 11 KB before the end, so today's code happened to return both fields.

So with today's code this session usually shows "Owner last asked: (nothing)", and while a turn is running it is dropped from the digest about one time in six.

Why a bigger tail does not fix it:

- Bytes from the end of a turn back to the last owner-typed message: median 20.8 MB, 90th percentile 71.2 MB, 99th 103 MB, maximum 172 MB.
- Of 3,739 `user`-role messages only 530 are typed by the owner; 3,209 are injected context (their text starts with a tag). Of 3,364 turns, 2,184 were started by the goal, 63 by a scheduled heartbeat and about 210 by the owner (composer or phone).
- Bytes from the end of a turn back to the last reply: median 3.2 KB, 90th percentile 3.8 KB, 99th 858 KB, maximum 9.4 MB.

Line lengths (one record per line):

| Measure | Bytes |
|---|---|
| Median | 893 |
| 90th percentile | 4,436 |
| 99th percentile | 79,219 |
| 99.9th percentile | 4,307,361 |
| Longest | 32,598,166 |

- 785 lines are over 400 KB and hold 2.93 GB (83% of the file). 188 are over 4 MB, 8 over 16 MB, none over 64 MB.
- The long lines are tool output (`custom_tool_call_output` 1.80 GB in total, longest 32.6 MB; `function_call_output` 316 MB, longest 14.5 MB), the event copy of the same items (`event_msg`/`item_completed` 770 MB, longest 5.3 MB) and `compacted` records (131 of them, 489 MB, longest 10.7 MB).
- The records that matter are small: `task_started` at most 551 bytes, `task_complete` at most 5,258, assistant messages at most 5,619. Owner messages are at most 1.1 MB (11 carry an image).
- Any code that reads a whole line into memory must expect 33 MB today; `for line in file` over the whole file peaked at 139 MB.

Growth: 3.54 GB in 78 days is about 45 MB a day, or about 160 KB per five-minute share on average.

## 3. Reading the three facts from the end

### Record shapes at the end of the file

Every line is an object with keys `timestamp`, `ordinal`, `type`, `payload` (response items also `metadata`), in that order, and for `event_msg` and `response_item` the payload's first key is its own `type`. The type can therefore be read from the first 400 bytes of a line without parsing it.

| `type` / `payload.type` | Useful keys | Typical size |
|---|---|---|
| `event_msg` / `task_started` | `turn_id`, `started_at`, `turn_attribution.turn_trigger` | 0.5 KB |
| `event_msg` / `task_complete` | `turn_id`, `last_agent_message`, `completed_at`, `duration_ms` | 0.4 to 5 KB |
| `event_msg` / `turn_aborted` | `turn_id`, `reason` | 0.3 KB |
| `event_msg` / `thread_goal_updated` | `goal.objective`, `goal.status` | 1 KB |
| `event_msg` / `item_completed` | `item.type`, `item.content` | 0.4 KB to 5 MB |
| `response_item` / `message` | `role`, `content[]` (`input_text`, `output_text`, `input_image`), `phase` | 1 KB to 1.1 MB |
| `response_item` / tool calls and outputs | not needed | up to 33 MB |
| `turn_context`, `world_state`, `token_count`, `token_usage_record`, `thread_settings_applied`, `compacted` | `turn_context.cwd` only | up to 11 MB |

The last records of the file, in order: `task_started` (trigger `composer`), a `user` message, `world_state`, `turn_context`, a `developer` message, two `function_call_output`, a second `user` message, two `item_completed`, an `assistant` message with `phase` `final_answer`, `token_usage_record`, `token_count`, `task_complete` (409 bytes, the final line).

### Last reply

`task_complete.payload.last_agent_message` is the reply text. It was present in 3,339 of 3,355 turn ends, and equal to the preceding assistant message in 532 of 573 turns checked. At the end of a turn it is the last line of the file, so a 400 KB tail always holds it. Mid-turn, the newest `assistant` message with `phase` `commentary` is the progress note.

### Waiting for the owner

The last lifecycle record decides it:

- `task_complete` or `turn_aborted` last: the turn is over. All five aborts have `reason` `interrupted`.
- `task_started` last: working. Four turns in the file never got a completion (the next start came 6.5 minutes to 2.5 hours later), so "working" needs a staleness check against the modified time.
- An active goal restarts the session by itself: after `task_complete`, a `goal` turn starts a median of 0.1 s later (90th percentile 0.2 s). So "over, and the file has been quiet for more than a few seconds" means it is waiting.
- A scheduled heartbeat also wakes it (median 9.7 hours after the previous turn), so "waiting" does not mean nothing will happen without the owner.
- The newest lifecycle record is within 400 KB of the end 57% of the time, within 16 MB 93%, within 64 MB 99%.
- The file has no record type for a pending approval or a pending question to the owner. The only trace of a question is the trigger of the turn that answers it. Whether "it asked me something" can be told apart from "it finished" is not answered by this file.

### Last owner request

Three sources, cheapest first:

1. The `user` message in the tail, as today. Right when the owner typed last; usually absent.
2. `thread_goal_updated.goal` (`objective`, `status` of `active` or `paused`). 82 records in the file; the newest was 13 MB from the end. For a goal-driven session this is what the session is working on, and may serve better than a typed message from days ago.
3. A backward walk until an owner message is found.

`item_completed` with `item.type` `UserMessage` (625 records) marks real input more cleanly than the `<` prefix rule: 528 of 530 owner messages have one within six records. It also marks heartbeat and question-reply input, so the two rules are best used together.

### A backward walk, measured

Prototype (kept out of the repo): read 1 MB chunks from the end, find line boundaries, read only the first 400 bytes of each line, and parse a line only when its prefix says lifecycle or message and it is under 2 MB. Stop when state, reply and request are all found.

| End of file placed at | Walked back | Time | Peak memory |
|---|---|---|---|
| The real end | 1 MB | 0.03 s | 1.1 MB |
| A median turn end | 21 MB | 1.5 s | 2.1 MB |
| A 90th percentile turn end | 71 MB | 1.5 s | 2.1 MB |
| The worst turn end | 173 MB | 1.0 s | 2.1 MB |
| Just after a 32 MB line, mid-turn | 44 MB | 0.2 s | 2.1 MB |

Time follows the number of lines, not the bytes (about 5,000 lines in the slow cases). The disk cache was warm from the indexing pass; a cold read of 173 MB at the measured 147 MB/s adds about a second.

### Cheapest design that covers every case

- State and reply: keep the tail read, but take them from `task_started`, `task_complete` and `turn_aborted`. No extra cost.
- Request: the tray is one long-lived process sharing every 300 s. Do the backward walk once per file, then keep per path the byte offset reached, the last owner request and the last goal. Each later run reads only the bytes added since (about 160 KB on average), with the same prefix-only rule so a 33 MB line is skipped, not loaded.
- If the file is shorter than the remembered offset, start again.
- Cap the backward walk (256 MB covered every case in this file) and fall back to the goal's objective.

## Not checked

- `ABOGI_SESSION_DIRS` in `.env`, so whether a WSL run sees the Windows folder.
- Timings from native Windows Python, and with a cold disk cache.
- `compacted` records hold `retained_context.user_messages` (a list of 8 in the newest one), which might give recent owner requests from one record. They occur about every 27 MB and are up to 10.7 MB each, so they were not pursued.
- Other Codex versions: the three shapes of `task_started` and five of `task_complete` in this file show the format changed over the 78 days (`turn_attribution` is absent from 882 older turns).
