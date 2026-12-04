# 03: Hub alerts

**What to build:** Alerts for a site's traffic below half its 7-day average (when that average is at least 20 a day), an analytics post an hour past its usual time, and Hermes's brief not in by 06:00. They go through the same queue as the other alerts: said once, held in quiet hours. See [the spec](../../issues/19-spec-hub-reader.md).

**Blocked by:** 01.

**Status:** done

- [x] Drop alert, once per site and day, only when the 7-day average is at least 20.
- [x] Late feed: an hour past the middle of its last 7 posting times, once per feed and day; needs at least 3 past posts.
- [x] Late brief: 06:00 with nothing since midnight, once a day.
- [x] Tests for each, and that a late alert at night is held like any other.
- [x] `uv run ruff check . && uv run pytest -q` pass. No owner data in any committed file.
