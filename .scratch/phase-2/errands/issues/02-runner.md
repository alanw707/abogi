# 02: The runner on the home machine

**What to build:** The bot's side: a separate copy with a dead push address, Claude Code with deny rules, questions and reports by marker, the limits, stopping, restarts, the push and pull request, clean-up. See [the spec](../../issues/25-spec-errands.md).

**Blocked by:** 01.

**Status:** done

- [x] Start, question, done, stop, cap, busy owner session, restart.
- [x] Push by URL and `gh pr create` on the approved request.
- [x] Merged copies removed daily; 14 days unmerged named once.
