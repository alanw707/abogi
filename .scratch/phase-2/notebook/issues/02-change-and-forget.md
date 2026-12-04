# 02: Changing and forgetting entries

**What to build:** Abogi sets one field of an entry when the owner tells it, creating the entry if it is new, and says the old and new value; it runs alone and is recorded as "ran alone". Deleting an entry is held for "Abogi, approve". See [the spec](../../issues/20-spec-notebook.md).

**Blocked by:** 01.

**Status:** done

- [x] `note_in_notebook` for projects and people; refused past 25,000 characters.
- [x] Through the loop it runs without approval and reaches the ran-alone record.
- [x] `forget_notebook_entry` is outward, with a read-back naming the entry.
- [x] Tests for each.
