"""When Abogi speaks first: briefings and alerts, without audio or OS code.

- A **briefing** is due at each time in `ABOGI_BRIEFING_TIMES` (local, such
  as "07:30,17:45"), once a day each. It fires only within `GRACE` of its time,
  so starting the bot at noon does not trigger the morning briefing.
- **Alerts** come from the hosted agent's code-only alert check (see
  `abogi.skills.alerts`). `AlertQueue` says each one once, even though every
  check returns it again until it is no longer current.

The Discord bot raises both (`abogi.channels.unasked`) and writes them to the
outbox. The tray speaks new outbox items (`to_speak`) by sending a prompt into
the voice conversation, marked so the agent knows it did not come from the owner.
"""

from __future__ import annotations

import json
from collections import deque
from datetime import date, datetime, time, timedelta

GRACE = timedelta(minutes=30)
BRIEFING_PROMPT = "(Abogi briefing) Give me my briefing."
ALERT_PREFIX = "(Abogi alert) Tell me this in one short sentence: "


def parse_times(text: str) -> list[time]:
    """ "07:30, 17:45" -> [time(7, 30), time(17, 45)]; bad entries are ignored."""
    times = []
    for part in (text or "").split(","):
        try:
            times.append(time.fromisoformat(part.strip()))
        except ValueError:
            continue
    return sorted(times)


class Briefings:
    def __init__(self, times: list[time], done: set[tuple[date, time]] | None = None) -> None:
        self._times = times
        self._done: set[tuple[date, time]] = set(done or ())

    @property
    def done(self) -> set[tuple[date, time]]:
        """The (day, time) pairs already given, to save across restarts."""
        return set(self._done)

    def due(self, now: datetime) -> bool:
        """True once for each briefing time reached in the last `GRACE`."""
        for at in self._times:
            when = datetime.combine(now.date(), at, now.tzinfo)
            if when <= now < when + GRACE and (now.date(), at) not in self._done:
                self._done.add((now.date(), at))
                return True
        return False


class AlertQueue:
    """Alerts waiting to be spoken, each id at most once."""

    def __init__(self, remember: int = 500) -> None:
        self._seen: deque[str] = deque(maxlen=remember)
        self._waiting: deque[str] = deque()

    def add(self, alerts: list[dict[str, str]]) -> int:
        added = 0
        for alert in alerts:
            key, text = alert.get("id"), alert.get("text")
            if key and text and key not in self._seen:
                self._seen.append(key)
                self._waiting.append(text)
                added += 1
        return added

    def pop(self) -> str | None:
        return self._waiting.popleft() if self._waiting else None


def parse_alerts(answer: str) -> list[dict[str, str]]:
    """The alert check's JSON answer; anything unreadable counts as none."""
    try:
        alerts = json.loads(answer).get("alerts", [])
    except (ValueError, AttributeError):
        return []
    return [a for a in alerts if isinstance(a, dict)]


def alert_prompt(text: str) -> str:
    return ALERT_PREFIX + text


# --- the tray: speak from the outbox the bot writes -----------------------------------

RECENT_USE_MINUTES = 10.0
SPOKEN_LINES = 3
REST = "The rest is in Discord."
SAY_AS_WRITTEN = {
    "briefing": "(Abogi briefing) Say this as written: ",
    "alert": "(Abogi alert) Say this as written: ",
}


def spoken_text(item: dict[str, str]) -> str:
    """An alert whole; a briefing's first three non-empty lines, then where the rest is."""
    text = str(item.get("text") or "").strip()
    if item.get("kind") != "briefing":
        return text
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) <= SPOKEN_LINES:
        return " ".join(lines)
    return " ".join([*lines[:SPOKEN_LINES], REST])


def to_speak(
    items: list[dict[str, str]], last_seen: str | None, minutes_idle: float
) -> tuple[list[str], str | None]:
    """What the tray says now, and the new last-seen id.

    `last_seen` is None on the tray's first read: everything already there is
    old. An id no longer in the outbox (trimmed away) also counts everything
    as seen, rather than replay old items. New items are spoken only when the
    PC was used in the last 10 minutes; otherwise they are marked seen.
    """
    ids = [str(item["id"]) for item in items]
    newest = ids[-1] if ids else (last_seen or "")
    if last_seen is None or (last_seen and last_seen not in ids):
        return [], newest
    new = items[ids.index(last_seen) + 1:] if last_seen else items
    if not new or minutes_idle > RECENT_USE_MINUTES:
        return [], newest
    return [SAY_AS_WRITTEN.get(item.get("kind", ""), SAY_AS_WRITTEN["alert"]) + spoken_text(item) for item in new], newest
