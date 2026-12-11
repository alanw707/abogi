"""Unasked work, done by the Discord bot alone: briefings, alerts and the outbox.

The bot on the home machine is the one process that raises things nobody
asked for ("Where unasked work runs"). `Unasked.step(now)` runs every 30
seconds:

- **Briefings** at each time in `ABOGI_BRIEFING_TIMES` (07:00 when empty,
  none when `off`), once a day each and only within 30 minutes of the time. Which times have
  fired today is saved next to the outbox, so a restart does not repeat one.
  The briefing is asked of the hosted agent in Abogi's channel's
  conversation, so a reply under it continues the same conversation.
- **Alerts** every `ABOGI_ALERT_EVERY` seconds (none when 0), from the
  code-only alert check, each said once. Between 22:00 and 07:00 (quiet hours) a new alert
  is held and listed at the end of the next briefing, by code.
- Each briefing and alert is posted where only the owner can read it
  (`PrivatePoster`: Abogi's channel while private, else their direct
  messages), recorded in the History as "ran alone" when it went to the
  channel, and appended to the **outbox**, which the voice tray reads.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import uuid
from collections.abc import Awaitable, Callable, Mapping
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from abogi.channels.proactive import BRIEFING_PROMPT, AlertQueue, Briefings, parse_times
from abogi.connectors.discord import CHANNEL

logger = logging.getLogger("abogi.unasked")

DEFAULT_TIMES = "07:00"
QUIET_FROM, QUIET_UNTIL = time(22, 0), time(7, 0)
HELD_HEADING = "While you were away:"
KEEP_ITEMS = 200
REPO = Path(__file__).resolve().parents[3]


def quiet(now: datetime) -> bool:
    """Quiet hours: 22:00 to 07:00, the owner's local time. Fixed, no setting."""
    return now.time() >= QUIET_FROM or now.time() < QUIET_UNTIL


def owner_data_folder(env: Mapping[str, str] | None = None) -> Path:
    """Where the outbox and its state live: the checkout's git-ignored `history/`.

    The bot (in WSL) and the tray (on Windows, over \\\\wsl.localhost) run
    from the same checkout, so the same relative path reaches the same file.
    """
    env = os.environ if env is None else env
    override = (env.get("ABOGI_OUTBOX") or "").strip()
    return Path(override).parent if override else REPO / "history"


def outbox_path(env: Mapping[str, str] | None = None) -> Path:
    env = os.environ if env is None else env
    override = (env.get("ABOGI_OUTBOX") or "").strip()
    return Path(override) if override else owner_data_folder(env) / "outbox.jsonl"


def _write_atomically(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(temporary, path)


class Outbox:
    """Briefings and alerts for the tray: JSON lines of `id`, `at`, `kind`, `text`.

    Only the newest `keep` items are kept; the file is rewritten through a
    temporary file and a rename, so a reader never sees half a file.
    """

    def __init__(self, path: Path, keep: int = KEEP_ITEMS) -> None:
        self.path = path
        self._keep = keep

    def read(self) -> list[dict[str, str]]:
        return read_outbox(self.path)

    def append(self, kind: str, text: str, at: datetime) -> dict[str, str]:
        item = {"id": uuid.uuid4().hex[:12], "at": at.isoformat(timespec="seconds"), "kind": kind, "text": text}
        items = [*self.read(), item][-self._keep:]
        _write_atomically(self.path, "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))
        return item


def read_outbox(path: Path) -> list[dict[str, str]]:
    """The outbox's items, oldest first; unreadable lines are skipped."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    items = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("id") and item.get("kind") in ("briefing", "alert"):
            items.append(item)
    return items


class FiredToday:
    """The briefing times that have fired today, kept in a small file across restarts."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> set[tuple[date, time]]:
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            day = date.fromisoformat(saved["date"])
            return {(day, time.fromisoformat(t)) for t in saved.get("times", [])}
        except (FileNotFoundError, ValueError, KeyError, TypeError):
            return set()

    def save(self, fired: set[tuple[date, time]], today: date) -> None:
        times = sorted(t.isoformat(timespec="minutes") for d, t in fired if d == today)
        _write_atomically(self._path, json.dumps({"date": today.isoformat(), "times": times}))


class Unasked:
    """One step of the bot's unasked work. Everything at its edges is passed in.

    - `ask(prompt)`: the hosted agent's answer, in Abogi's channel's conversation.
    - `check_alerts()`: the code-only alert check's alerts (`{"id", "text"}`).
    - `poster.deliver(text)`: posts where only the owner can read; returns where.
    - `history.record(read_back, outcome, when, ran_alone=True)`, or None.
    """

    def __init__(
        self,
        *,
        ask: Callable[[str], Awaitable[str]],
        check_alerts: Callable[[], Awaitable[list[dict[str, str]]]],
        poster: Any,
        history: Any,
        outbox: Outbox,
        fired: FiredToday,
        times: str = "",
        alert_every: float = 300.0,
        hub: Any = None,
        notion: Any = None,
        lessons: Any = None,
        lessons_week: Path | None = None,
        errands: Any = None,
    ) -> None:
        self._errands = errands
        self._lessons = lessons
        self._lessons_week = lessons_week
        self._hub = hub
        self._notion = notion
        self._ask = ask
        self._check_alerts = check_alerts
        self._poster = poster
        self._history = history
        self._outbox = outbox
        self._fired = fired
        off = (times or "").strip().lower() == "off"
        self._briefings = Briefings(
            [] if off else parse_times(times) or parse_times(DEFAULT_TIMES), done=fired.load()
        )
        self._alerts = AlertQueue()
        self._alert_every = alert_every
        self._last_check: datetime | None = None
        self._held: list[str] = []  # alerts raised in quiet hours, for the next briefing

    async def step(self, now: datetime) -> None:
        if self._briefings.due(now):
            self._fired.save(self._briefings.done, now.date())
            await self._brief(now)
        if self._alert_every and (
            self._last_check is None or (now - self._last_check).total_seconds() >= self._alert_every
        ):
            self._last_check = now
            await self._raise_alerts(now)

    async def _brief(self, now: datetime) -> None:
        try:
            text = (await self._ask(BRIEFING_PROMPT)).strip() or "Nothing needs you."
        except Exception as error:  # noqa: BLE001 - say something rather than nothing
            logger.warning("Composing the briefing failed: %s: %s", type(error).__name__, error)
            text = f"I could not put your briefing together ({type(error).__name__})."
        if self._hub is not None:
            try:
                opening, closing = await self._hub.briefing(now)
                text = "\n\n".join(part for part in (opening, text, closing) if part)
            except Exception as error:  # noqa: BLE001 - the briefing goes out without the hub
                logger.warning("Reading the hub for the briefing failed: %s: %s", type(error).__name__, error)
        if self._notion is not None:
            try:
                text += "\n\n" + await self._notion.briefing_line(now)
            except Exception as error:  # noqa: BLE001 - the briefing goes out without Notion
                logger.warning("Reading Notion for the briefing failed: %s: %s", type(error).__name__, error)
        if self._errands is not None:
            try:
                lines = await self._errands.briefing_lines(now)
                if lines:
                    text += "\n\n" + "\n".join(f"- {line}" for line in lines)
            except Exception as error:  # noqa: BLE001 - the briefing goes out without it
                logger.warning("Reading the errands failed: %s: %s", type(error).__name__, error)
        if self._lessons is not None:
            try:
                line = await self._weekly_lessons(now)
                if line:
                    text += f"\n\n{line}"
            except Exception as error:  # noqa: BLE001 - the briefing goes out without it
                logger.warning("Counting lessons failed: %s: %s", type(error).__name__, error)
        if self._held:
            text += f"\n\n{HELD_HEADING}\n" + "\n".join(f"- {alert}" for alert in self._held)
            self._held = []
        await self._deliver("briefing", text, now)

    async def _weekly_lessons(self, now: datetime) -> str:
        """The week's first briefing counts the lessons added in the last seven days."""
        from abogi.lessons import week_start

        week = week_start(now.date()).isoformat()
        if self._lessons_week is not None and self._lessons_week.exists():
            if self._lessons_week.read_text().strip() == week:
                return ""
        count = await self._lessons.added_since(now.date() - timedelta(days=7))
        if self._lessons_week is not None:
            self._lessons_week.parent.mkdir(parents=True, exist_ok=True)
            self._lessons_week.write_text(week)
        if not count:
            return ""
        return f"Learned this week: {count} lesson{'s' if count != 1 else ''} (ask me to read them)."

    async def _raise_alerts(self, now: datetime) -> None:
        try:
            self._alerts.add(await self._check_alerts())
        except Exception as error:  # noqa: BLE001 - try again at the next check
            logger.warning("Alert check failed: %s: %s", type(error).__name__, error)
        if self._hub is not None:
            try:
                self._alerts.add(await self._hub.alerts(now))
            except Exception as error:  # noqa: BLE001 - try again at the next check
                logger.warning("Reading the hub for alerts failed: %s: %s", type(error).__name__, error)
        while (alert := self._alerts.pop()) is not None:
            if quiet(now):
                logger.info("Quiet hours: holding an alert for the next briefing.")
                self._held.append(alert)
            else:
                await self._deliver("alert", alert, now)

    async def _deliver(self, kind: str, text: str, now: datetime) -> None:
        posted = f"Alert: {text}" if kind == "alert" else text
        try:
            where = await self._poster.deliver(posted)
            logger.info("Posted the %s in %s.", kind, where)
            if where == CHANNEL and self._history is not None:
                await self._history.record(f"Post the {kind} in Abogi's channel.", "Posted.", now, ran_alone=True)
        except Exception as error:  # noqa: BLE001 - the tray may still say it
            logger.warning("Posting the %s failed: %s: %s", kind, type(error).__name__, error)
        try:
            self._outbox.append(kind, text, now)
        except OSError as error:
            logger.warning("Writing the outbox failed: %s: %s", type(error).__name__, error)
