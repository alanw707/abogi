# 01: Reading Notion tasks

**What to build:** The Notion connector: its sign-in, finding the task database, reading its fields by type, and `list_tasks` with its narrowing. See [the spec](../../issues/21-spec-notion.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] HTTP fetch with `Notion-Version: 2026-03-11`, the 429 rule, and the 403/404 wording.
- [x] The database found by search or `ABOGI_NOTION_TASKS`; several found asks for the variable.
- [x] Fields by type; done by the Complete group or a "Done" select value.
- [x] `list_tasks`: open only, by tag, waiting on, due within N days; sorted; 25 at most.
- [x] Token from `ABOGI_NOTION_TOKEN` or Key Vault; joins `load_connectors()`; `save-secret.sh notion`.
- [x] Tests with a made-up schema.
