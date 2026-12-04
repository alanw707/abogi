# 03: Drafting project entries

**What to build:** `python -m abogi.notebook draft` writes one project entry per folder in `~/projects` to `history/notebook-draft.md`, from facts the machine, the hub's server and GitHub give; `confirm` saves the edited draft. See [the spec](../../issues/20-spec-notebook.md).

**Blocked by:** 01.

**Status:** done

- [x] Facts: the git remote, the last commit, the folder's age, a Discord channel of the same name and its category, the repository's website.
- [x] Entries from facts: fields with no match left out; inactive after 90 days untouched or in an archive category.
- [x] A rerun keeps saved entries, fills only missing fields, and lists proposed status changes at the top.
- [x] `confirm` checks the draft parses and fits, saves it, and removes the draft.
- [x] README: the commands, and `show` and `edit`.
- [x] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
