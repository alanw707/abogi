# 02: Site lines in the briefing

**What to build:** The briefing opens with whether Hermes's brief came in, and ends with "Sites yesterday": one line per site, written by code, with the change against its 7-day average. See [the spec](../../issues/19-spec-hub-reader.md).

**Blocked by:** 01.

**Status:** done

- [x] "Hermes's brief came in at 5:01 AM." or "Hermes's brief has not come in." opens the briefing.
- [x] One line per site for yesterday; "no figures for yesterday" when its post did not come.
- [x] A hub that cannot be read leaves the briefing as it was, and the log says why.
- [x] Tests through `Unasked.step` with a fake hub.
