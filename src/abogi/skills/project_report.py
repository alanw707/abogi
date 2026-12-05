"""Where a named project stands (slice 6).

`project_report` looks the name up in the Notebook and gathers what Abogi
already reads about that project, in a fixed order: the latest coding session
for its folder, the last messages in its Discord channel, its open Notion
tasks (tagged with any of its names), and an analytics line only when the
numbers are unusual. It ends with a "Next:" line when there is a clear place to
resume, and starts nothing: starting work is an errand (slice 9).

Each part that cannot be read becomes one short line, so the report always
comes back. Asked by voice, the full report is also posted in Abogi's channel,
which runs alone (ADR 0005).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import PureWindowsPath
from typing import Any

from abogi.core.loop import Tool

SESSION_QUIET = timedelta(minutes=15)  # a session busier than this may still be replying
MESSAGES = 5
TASKS = 5


class ProjectReport:
    def __init__(
        self,
        store: Any,
        discord: Any = None,
        notion: Any = None,
        poster: Any = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._store = store
        self._discord = discord
        self._notion = notion
        self._poster = poster
        self._clock = clock

    def tool(self) -> Tool:
        async def run(arguments: dict[str, Any]) -> str:
            return await self.report(str(arguments.get("name", "")), post=bool(arguments.get("post")))

        return Tool(
            "project_report",
            "Where one of the owner's projects stands, by any of its names: its latest coding session, "
            "the last messages in its Discord channel, its open Notion tasks, unusual analytics, and the "
            "next step when there is a clear one. Use it whenever the owner asks how a named project is "
            "going. By voice, say only two or three sentences of it and set post, which puts the full "
            "report in the owner's private channel. It starts no work.",
            {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "The project's name, as the owner said it."},
                    "post": {"type": "boolean", "description": "True when the owner spoke rather than typed."},
                },
                "required": ["name"],
            },
            run,
        )

    async def report(self, name: str, post: bool = False) -> str:
        from abogi.notebook import PROJECTS, Notebook, _plain, find

        try:
            entries = await Notebook(self._store).entries(PROJECTS)
        except Exception as error:  # noqa: BLE001
            return f"The notebook is unavailable ({type(error).__name__})."
        found, nearest = find(entries, name)
        if not found:
            hint = f" The closest: {', '.join(nearest)}." if nearest else ""
            return f"No project called {name!r} in the notebook.{hint}"
        if len(found) > 1:
            return "Which one? " + ", ".join(e.name for e in found)
        entry = found[0]
        now = self._clock()
        session, tasks, messages, analytics = await asyncio.gather(
            self._session(entry, now), self._tasks(entry), self._messages(entry), self._analytics(entry, now)
        )
        heading = f"**{entry.name}**"
        if _plain(name) not in (_plain(n) for n in entry.names()):
            heading += f" (taken for '{name}')"
        lines = [heading, session.text, messages, tasks.text]
        if analytics:
            lines.append(analytics)
        next_step = tasks.next_step or session.next_step
        if next_step:
            lines.append(f"Next: {next_step}")
        text = "\n\n".join(lines)
        if post and self._poster is not None and getattr(self._poster, "configured", False):
            try:
                await self._poster.deliver(text)
                text += "\n\n(The full report is in your private channel.)"
            except Exception as error:  # noqa: BLE001 - the report still comes back
                text += f"\n\n(Posting the full report failed: {type(error).__name__}.)"
        return text

    # --- the parts ---------------------------------------------------------------

    async def _session(self, entry: Any, now: datetime) -> _Part:
        from abogi.notebook import _plain
        from abogi.sessions import SESSIONS, Session, _ago

        try:
            data = json.loads(await asyncio.to_thread(self._store.get, SESSIONS) or "")
            sessions = [Session(**s) for s in data["sessions"]]
        except Exception:  # noqa: BLE001 - nothing shared, or an older or broken digest
            return _Part("Coding session: none shared from the home machine.")
        folder = entry.fields.get("Folder", "").strip()
        wanted = [_plain(PureWindowsPath(folder).name)] if folder else [_plain(n) for n in entry.names()]
        mine = [s for s in sessions if _plain(s.project) in wanted]
        if not mine:
            return _Part("Coding session: none in the last two weeks.")
        latest = mine[0]  # the digest is newest first
        active = datetime.fromisoformat(latest.active)
        title = f' "{latest.title}"' if latest.title else ""
        text = (
            f"Coding session: {latest.tool}{title}, active {_ago(active, now)}. "
            f"Your last request: {latest.asked or '(none)'}"
        )
        next_step = ""
        if latest.waiting and now - active >= SESSION_QUIET and latest.asked:
            text += " It stopped before replying."
            next_step = f"pick up the cut-off session: {latest.asked}"
        return _Part(text, next_step)

    async def _messages(self, entry: Any) -> str:
        channel = entry.fields.get("Discord", "").strip().lstrip("#")
        if not channel:
            return "Discord: no channel in the notebook entry."
        if self._discord is None:
            return "Discord: not connected."
        try:
            return await self._discord.read_channel(channel, limit=MESSAGES)
        except Exception as error:  # noqa: BLE001
            return f"Discord: could not read #{channel} ({error})."

    async def _tasks(self, entry: Any) -> _Part:
        from abogi.notebook import _plain

        if self._notion is None:
            return _Part("Notion: not connected.")
        try:
            _, schema = await self._notion.source()
            tasks = await self._notion.open_tasks()
        except Exception as error:  # noqa: BLE001
            return _Part(f"Notion: could not read the tasks ({error}).")
        names = {_plain(n) for n in entry.names()}
        mine = [t for t in tasks if any(_plain(tag) in names for tag in t.tags)]
        if not mine:
            return _Part("Notion: no open tasks tagged with this project.")
        lines = [t.line() for t in mine[:TASKS]]
        if len(mine) > TASKS:
            lines.append(f"…and {len(mine) - TASKS} more.")
        working = [t for t in mine if t.status in schema.in_progress]
        next_step = f"carry on with '{working[0].title}' (in progress in Notion)" if len(working) == 1 else ""
        return _Part("Notion tasks:\n" + "\n".join(lines), next_step)

    async def _analytics(self, entry: Any, now: datetime) -> str:
        from abogi.skills.hub import DROP_FLOOR, average, feed_from

        channel = entry.fields.get("Analytics", "").strip().lstrip("#")
        if not channel or self._discord is None:
            return ""
        try:
            feed = feed_from(channel, await self._discord.messages(channel, limit=10))
        except Exception:  # noqa: BLE001 - the line appears only when something is unusual
            return ""
        yesterday = now.date() - timedelta(days=1)
        day = next((d for d in feed.days if d.day == yesterday), None)
        if day is None:
            return "Analytics: no figures for yesterday."
        mean = average(feed, yesterday)
        if mean is not None and mean >= DROP_FLOOR and day.sessions < mean / 2:
            return f"Analytics: {day.sessions} sessions yesterday, under half the 7-day average of {mean:.0f}."
        return ""


class _Part:
    def __init__(self, text: str, next_step: str = "") -> None:
        self.text = text
        self.next_step = next_step
