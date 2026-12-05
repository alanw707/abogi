# Spec: Notion connector

Type: spec
Status: done
Label: done
Slice: 5 of [Rank the slices](15-rank-the-slices.md)
From: [07](07-what-the-notebook-holds.md), [16](16-what-notion-lets-abogi-read-and-add.md)

## Problem Statement

What the owner owes, and what others owe the owner, lives as tasks in the owner's Notion. Abogi cannot see them, so the owner checks Notion separately, and a promise made on a call has to be typed in by hand.

## Solution

A Notion connector that reads the owner's task database and adds a task after "Abogi, approve". Abogi lists open tasks on request, narrowed by tag, by what is waiting on others, or by what is due soon, and the morning briefing gets one Notion line. Abogi never edits or closes a task.

## Facts checked (2026-12-04, from the research for ticket 16)

- The REST API finds a data source with search, queries it with filters and sorts, and adds a row with `POST /v1/pages`.
- An internal connection token reaches only what the owner shares with it; Read content and Insert content are enough.
- 180 requests a minute per connection below Business; a 429 carries `Retry-After`.
- The shape of the owner's task database was not checked.

## Decisions (grilled with the owner, 2026-12-04, recommended answers taken)

1. **Sign-in**: an internal connection token with Read content and Insert content, shared with the task database only. Locally `ABOGI_NOTION_TOKEN`; the hosted agent reads the Key Vault secret `notion-token` (`ABOGI_NOTION_TOKEN_SECRET`) from the vault `ABOGI_NOTION_TOKEN_VAULT` names. Without either there is no connector, so an unset Notion never shows tools that fail. `scripts/save-secret.sh notion` saves it from the clipboard to both.
2. **Finding the database**: by search; the token sees one database. If it sees several, Abogi asks for `ABOGI_NOTION_TASKS` (a database URL or id) and names what it found. `ABOGI_NOTION_TASKS`, when set, wins.
3. **Reading the fields**: by type. The title property; the first status property, else a select named "Status"; the first multi-select (tags); the first date (due). Done is a status in Notion's Complete group, or a select value named Done.
4. **Reading tool**: `list_tasks` gives open tasks, narrowed by a tag, by "waiting on" only, or by due within N days; sorted by due date (none last), then by last edited; at most 25 lines and a count of the rest. Each line: title, status, due date, tags.
5. **Adding**: `add_notion_task(title, due?, tags?, waiting_on?)`, outward, held for "Abogi, approve", read back as "Add a Notion task: 'title', due Fri Dec 12, tagged X." Abogi never edits or closes a task; the tool description says so.
6. **Waiting on**: a task is waiting if its status contains "waiting" or it has the tag "Waiting on". `waiting_on` sets a "waiting" status if the database has one, else adds the tag "Waiting on" and "(waiting on Name)" to the title.
7. **Briefing**: one line after the hub's site lines: overdue and due-today tasks (up to 3 names) and how many wait on others. If Notion cannot be read, the line is left out and the log says why.
8. **Limits and errors**: `Notion-Version: 2026-03-11`. A 429 is retried once when `Retry-After` is 5 seconds or less, else "Notion is busy, try again in a minute". An add is never retried. A 403 or 404 says the database is not shared with the connection and how to share it.

## Implementation Decisions

- `abogi.connectors.notion` holds the HTTP fetch (version header, the 429 rule, error wording), the schema read by type, task parsing, the connector and its two tools, and the briefing line. It joins `load_connectors()`.
- The database's data source and schema are read once per process and kept.
- The Discord bot builds the same connector from `.env` and passes it to the briefing; without a token it has none.

## Testing Decisions

Pure tests with a fake fetch and a made-up schema: finding the database (one, several, set by env); the schema by type, status and select variants; open tasks and the narrowing; sorting and the 25 cap; the add body for each waiting case and its read-back; the 429 and 403 wording; the briefing line and its place in the briefing. Through the loop: `add_notion_task` is held. Calls to the real Notion are not tested.

## Out of Scope

Editing or closing tasks; more than one task database; reading page bodies or comments; Notion's hosted MCP server; Notion alerts.
