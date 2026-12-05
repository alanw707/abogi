"""The board: one pinned message at the top of Abogi's channel, edited in place.

In this order ("One place to work from"): what waits on the owner (held
approvals and errand questions), the errands and their state, alerts raised
today, and Notion tasks due today or overdue. Calendar, mail and markets stay
in the briefing. An edit pings no one, so the board also updates in quiet
hours. It is edited only when its text changes, at most once a minute, and
only while the channel is private (ADR 0005); otherwise it waits.

When the text outgrows one Discord message, sections are cut short and the
log says so: that is the sign, decided with the owner, that a page is due.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

logger = logging.getLogger("abogi.board")

LIMIT = 2000  # one Discord message
EDIT_EVERY = timedelta(minutes=1)
HELD = "abogi-held"  # written by the hosted agent: the steps waiting for "Abogi, approve"
PER_SECTION = 8


@dataclass
class Parts:
    waiting: list[str] = field(default_factory=list)
    errands: list[str] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)
    tasks: list[str] = field(default_factory=list)


def render(parts: Parts, now: datetime, limit: int = LIMIT) -> tuple[str, bool]:
    """The board's text, and whether anything was cut to fit one message."""
    sections = (
        ("Waiting on you", parts.waiting, "Nothing."),
        ("Errands", parts.errands, "None."),
        ("Alerts today", parts.alerts, "None."),
        ("Notion: due today", parts.tasks, "Nothing."),
    )
    per = PER_SECTION
    while True:
        cut = False
        lines = [f"**Board** (updated {now:%a %b} {now.day}, {now:%I:%M %p})".replace(" 0", " ")]
        for title, items, empty in sections:
            lines.append(f"\n**{title}**")
            shown = items[:per]
            lines += [f"- {item}" for item in shown] or [empty]
            if len(items) > per:
                lines.append(f"…and {len(items) - per} more.")
                cut = True
        text = "\n".join(lines)
        if len(text) <= limit or per == 1:
            return text[:limit], cut or len(text) > limit
        per -= 1


def held_lines(raw: str | None, now: datetime) -> list[str]:
    """Steps the hosted agent holds for approval, still within their wait."""
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return []
    lines = []
    for step in data.get("held", []):
        try:
            if datetime.fromisoformat(step["expires"]) > now:
                lines.append(f"Approve? {step['read_back']} (say \"Abogi, approve\" where it was read back)")
        except (KeyError, TypeError, ValueError):
            continue
    return lines


def alerts_on(outbox: list[dict[str, str]], now: datetime) -> list[str]:
    """The alerts the outbox shows were raised today, oldest first."""
    today = now.date().isoformat()
    return [i["text"] for i in outbox if i.get("kind") == "alert" and i.get("at", "")[:10] == today]


def errand_lines(errands: list[Any]) -> tuple[list[str], list[str]]:
    """(questions waiting on the owner, one line per errand), with a link to each thread."""
    from abogi.errands import CLEARED, STATE_WORDS, WAITING

    waiting, lines = [], []
    for errand in errands:
        if errand.state == CLEARED:
            continue
        where = f" <#{errand.thread}>" if errand.thread else ""
        if errand.state == WAITING:
            waiting.append(f"{errand.project} errand asks: {errand.note[:200]}{where}")
        lines.append(f"{errand.project}: {errand.job[:80]} ({STATE_WORDS.get(errand.state, errand.state)}){where}")
    return waiting, lines


class Board:
    def __init__(
        self,
        fetch: Callable[..., Awaitable[Any]],
        channel: str,
        poster: Any,
        state_file: Path,
        *,
        store: Any = None,
        errands: Any = None,
        notion: Any = None,
        alerts_today: Callable[[datetime], list[str]] = lambda now: [],
    ) -> None:
        self._fetch = fetch
        self._channel = channel
        self._poster = poster
        self._state_file = state_file
        self._store = store
        self._errands = errands
        self._notion = notion
        self._alerts_today = alerts_today
        self._last_edit: datetime | None = None
        self._told_cut = False

    def _state(self) -> dict[str, str]:
        try:
            return json.loads(self._state_file.read_text())
        except (OSError, ValueError):
            return {}

    def _save_state(self, state: dict[str, str]) -> None:
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        self._state_file.write_text(json.dumps(state))

    async def parts(self, now: datetime) -> Parts:
        import asyncio

        parts = Parts(alerts=list(self._alerts_today(now)))
        if self._store is not None:
            try:
                parts.waiting += held_lines(await asyncio.to_thread(self._store.get, HELD), now)
            except Exception as error:  # noqa: BLE001 - the board goes up without them
                logger.info("Reading held steps failed: %s", type(error).__name__)
        if self._errands is not None:
            waiting, lines = errand_lines((await self._errands.book()).errands)
            if hasattr(self._errands, "handoff_lines"):
                try:
                    waiting += await self._errands.handoff_lines(now)
                except Exception as error:  # noqa: BLE001
                    logger.info("Reading handoffs failed: %s", type(error).__name__)
            parts.waiting += waiting
            parts.errands = lines
        if self._notion is not None:
            try:
                today = now.date()
                tasks = await self._notion.open_tasks()
                parts.tasks = [
                    t.title + (" (overdue)" if t.due < today else "") for t in tasks if t.due and t.due <= today
                ]
            except Exception as error:  # noqa: BLE001
                parts.tasks = [f"Notion could not be read ({type(error).__name__})."]
        return parts

    async def step(self, now: datetime) -> None:
        if self._last_edit is not None and now - self._last_edit < EDIT_EVERY:
            return
        if not (await self._poster.privacy()).private:
            return  # the board shows only what the owner may see
        text, cut = render(await self.parts(now), now)
        if cut and not self._told_cut:
            logger.warning("The board no longer fits one Discord message: time to bring back a page.")
            self._told_cut = True
        state = self._state()
        if state.get("text", "").split("\n", 1)[-1] == text.split("\n", 1)[-1]:
            return  # only the time would change
        self._last_edit = now
        message = state.get("message", "")
        if message:
            try:
                await self._fetch(f"/channels/{self._channel}/messages/{message}", {}, method="PATCH",
                                  body={"content": text, "allowed_mentions": {"parse": []}})
                self._save_state({"message": message, "text": text})
                return
            except Exception as error:  # noqa: BLE001 - deleted or unreachable: post a new one
                logger.info("Editing the board failed (%s); posting a new one.", type(error).__name__)
        made = await self._fetch(f"/channels/{self._channel}/messages", {}, method="POST",
                                 body={"content": text, "allowed_mentions": {"parse": []}})
        message = str(made["id"])
        try:
            await self._fetch(f"/channels/{self._channel}/pins/{message}", {}, method="PUT")
        except Exception as error:  # noqa: BLE001 - an unpinned board still works
            logger.warning("Pinning the board failed: %s: %s", type(error).__name__, error)
        self._save_state({"message": message, "text": text})
