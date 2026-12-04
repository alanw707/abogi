# 01: Notebook store and lookup

**What to build:** The Notebook's two documents in the Profile's store, their Markdown format, the matching by any name, and the tools to show one entry and list projects. See [the spec](../../issues/20-spec-notebook.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] Parse and render entries (`## Name`, `- Field: value`), keeping fields in order and unknown fields as they are.
- [x] Match by name or "Also called", ignoring case, spaces and punctuation; then close spellings (0.8); "which one?" for several, the closest names for none.
- [x] `look_up_notebook` shows an entry; `list_projects` gives names with active or inactive.
- [x] Tests with made-up projects.
