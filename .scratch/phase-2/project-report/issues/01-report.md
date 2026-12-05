# 01: The project report

**What to build:** `project_report(name)`: the Notebook lookup, the latest session, the channel's last messages, tagged Notion tasks, the unusual-analytics line, the Next line, and the post when asked by voice. See [the spec](../../issues/22-spec-project-report.md).

**Blocked by:** None (can start immediately).

**Status:** done

- [x] Lookup: the name taken, "which one?", none with the closest names.
- [x] Parts in a fixed order; each missing part is one line.
- [x] Session records gain `waiting`; the Next line from one task in progress or a cut-off session.
- [x] Analytics only when yesterday is missing or under half the average.
- [x] Built beside research in the hosted agent; tests with made-up projects.
