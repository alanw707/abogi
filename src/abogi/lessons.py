"""Lessons: how the owner wants each job done, learned from corrections (slice 7).

One Markdown document in the Profile's store (`abogi-lessons`), a `## job`
section per job and a line per lesson: `- 2026-12-04: rule (after: mistake)`.
The general lessons and an index of the rest ride on every turn, the briefing
lessons on a briefing; the rest are read by job with `read_lessons`.

Saving and forgetting run alone, because only the owner sees the record
(ADR 0005), and are recorded as "ran alone". A lesson can never loosen an
approval or a limit: such a rule is refused here, in code (ADR 0004).
`forget` also removes Profile lines, which until now could only be added.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from abogi.core.loop import Tool

LESSONS = "abogi-lessons"
LAST = "abogi-last-learned"  # {"kind": "lesson"|"profile", "job": ..., "line": ...}
JOBS = ("general", "briefing", "mail", "calendar", "research", "projects", "discord", "github", "errands")
MAX_PER_JOB = 20
MAX_CHARS = 25_000
LOOSENING = re.compile(
    r"approv|ask(ing)?( me)? (first|before)|without (asking|checking)|spend|budget|money|payment"
    r"|(cost|spending|session|errand|rate) limits?",
    re.IGNORECASE,
)
LOOSENING_REPLY = (
    "Not saved: a lesson cannot change approvals, limits or spending. Which steps run without "
    "approval is a separate decision (\"Steps that run without approval\"), made in code."
)
LINE = re.compile(r"^- (\d{4}-\d{2}-\d{2}): (.*?)(?: \(after: (.*)\))?$")


@dataclass(frozen=True)
class Lesson:
    job: str
    day: date
    rule: str
    mistake: str = ""

    def line(self) -> str:
        after = f" (after: {self.mistake})" if self.mistake else ""
        return f"- {self.day.isoformat()}: {self.rule}{after}"


def job_of(name: str) -> str:
    wanted = name.strip().lower()
    return wanted if wanted in JOBS else "general"


def parse(text: str | None) -> list[Lesson]:
    lessons, job = [], "general"
    for raw in (text or "").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            job = job_of(line[3:])
        elif match := LINE.match(line):
            lessons.append(Lesson(job, date.fromisoformat(match[1]), match[2].strip(), (match[3] or "").strip()))
    return lessons


def render(lessons: list[Lesson]) -> str:
    parts = ["# Lessons"]
    for job in JOBS:
        mine = [lesson.line() for lesson in lessons if lesson.job == job]
        if mine:
            parts.append(f"## {job}\n" + "\n".join(mine))
    return "\n\n".join(parts) + "\n"


def _words(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())


def _matches(about: str, text: str) -> bool:
    wanted = _words(about)
    return bool(wanted) and wanted in _words(text)


class Lessons:
    """The lessons record and the Profile's lines, over the Profile's store."""

    def __init__(self, store: Any, *, today: Callable[[], date] = date.today,
                 on_profile_change: Callable[[], None] = lambda: None) -> None:
        self._store = store
        self._today = today
        self._profile_changed = on_profile_change

    async def _get(self, name: str) -> str:
        return (await asyncio.to_thread(self._store.get, name)) or ""

    async def _set(self, name: str, text: str) -> None:
        await asyncio.to_thread(self._store.set, name, text)

    async def all(self) -> list[Lesson]:
        return parse(await self._get(LESSONS))

    # --- reading -----------------------------------------------------------------

    async def section(self, job: str) -> str:
        job = job_of(job)
        mine = [lesson for lesson in await self.all() if lesson.job == job]
        if not mine:
            return f"No lessons for {job} yet."
        return f"Lessons for {job}:\n" + "\n".join(lesson.line() for lesson in mine)

    async def context(self, briefing: bool = False) -> str:
        """What rides on a turn: general lessons, the briefing's on a briefing, an index of the rest."""
        lessons = await self.all()
        if not lessons:
            return ""
        parts = []
        for job in ("general", "briefing") if briefing else ("general",):
            mine = [lesson.line() for lesson in lessons if lesson.job == job]
            if mine:
                parts.append(f"Lessons for {job} (follow them):\n" + "\n".join(mine))
        shown = {"general", "briefing"} if briefing else {"general"}
        counts = {job: sum(1 for lesson in lessons if lesson.job == job) for job in JOBS if job not in shown}
        kept = [f"{job} ({n})" for job, n in counts.items() if n]
        if kept:
            parts.append(
                "Lessons kept for: " + ", ".join(kept)
                + ". Read a job's lessons with read_lessons before doing that job."
            )
        return "\n\n".join(parts)

    async def listing(self, job: str = "") -> str:
        lessons = await self.all()
        if job.strip():
            return await self.section(job)
        if not lessons:
            return "No lessons yet."
        return render(lessons).strip()

    async def profile_lines(self) -> str:
        lines = [line for line in (await self._get("abogi-profile")).splitlines() if line.strip()]
        return "\n".join(lines) if lines else "The profile is empty."

    async def added_since(self, day: date) -> int:
        return sum(1 for lesson in await self.all() if lesson.day >= day)

    # --- saving ------------------------------------------------------------------

    async def save(self, job: str, rule: str, mistake: str = "", replaces: str = "") -> str:
        rule, mistake = " ".join(rule.split()), " ".join(mistake.split())
        if not rule:
            return "Nothing to save."
        if LOOSENING.search(rule):
            return LOOSENING_REPLY
        job = job_of(job)
        lessons = await self.all()
        replaced = ""
        if replaces.strip():
            old = [lesson for lesson in lessons if lesson.job == job and _matches(replaces, lesson.rule)]
            if len(old) != 1:
                return f"Not saved: {len(old)} {job} lessons match {replaces!r}; say which one it replaces."
            lessons.remove(old[0])
            replaced = old[0].rule
        mine = [lesson for lesson in lessons if lesson.job == job]
        if len(mine) >= MAX_PER_JOB:
            return (
                f"Not saved: {job} already has {MAX_PER_JOB} lessons. Ask the owner which to drop:\n"
                + "\n".join(lesson.line() for lesson in mine)
            )
        lesson = Lesson(job, self._today(), rule, mistake)
        lessons.append(lesson)
        text = render(lessons)
        if len(text) > MAX_CHARS:
            return f"Not saved: the lessons record would pass {MAX_CHARS:,} characters."
        await self._set(LESSONS, text)
        await self.note_last("lesson", lesson.line(), job)
        reply = f"Noted for {job}: {rule}"
        return reply + (f" (replacing: {replaced})" if replaced else "")

    async def note_last(self, kind: str, line: str, job: str = "") -> None:
        try:
            await self._set(LAST, json.dumps({"kind": kind, "job": job, "line": line}))
        except Exception:  # noqa: BLE001 - only "forget that" needs it
            pass

    # --- forgetting --------------------------------------------------------------

    async def forget(self, about: str = "") -> str:
        lessons = await self.all()
        profile = await self._get("abogi-profile")
        if not about.strip():
            try:
                last = json.loads(await self._get(LAST) or "{}")
            except ValueError:
                last = {}
            line = last.get("line", "")
            if last.get("kind") == "lesson":
                kept = [lesson for lesson in lessons if lesson.line() != line]
                if len(kept) < len(lessons):
                    await self._set(LESSONS, render(kept))
                    await self._set(LAST, "{}")
                    return f"Forgot the {last.get('job') or 'general'} lesson: {_rule_of(line)}"
            elif last.get("kind") == "profile" and line in profile.splitlines():
                await self._save_profile([p for p in profile.splitlines() if p != line])
                await self._set(LAST, "{}")
                return f"Forgot from your profile: {line.removeprefix('- ')}"
            return "There is nothing recent to forget. Say what it was about."
        found = [("lesson", lesson.line(), lesson) for lesson in lessons if _matches(about, lesson.rule)]
        found += [("profile", p, None) for p in profile.splitlines() if p.strip() and _matches(about, p)]
        if not found:
            return f"No lesson or profile line mentions {about!r}."
        if len(found) > 1:
            return "Which one? " + " | ".join(
                f"{kind}: {_rule_of(line) if kind == 'lesson' else line.removeprefix('- ')}" for kind, line, _ in found
            )
        kind, line, lesson = found[0]
        if lesson is not None:
            await self._set(LESSONS, render([x for x in lessons if x != lesson]))
            return f"Forgot the {lesson.job} lesson: {lesson.rule}"
        await self._save_profile([p for p in profile.splitlines() if p != line])
        return f"Forgot from your profile: {line.removeprefix('- ')}"

    async def _save_profile(self, lines: list[str]) -> None:
        await self._set("abogi-profile", "\n".join(lines).rstrip() + "\n" if any(p.strip() for p in lines) else "")
        self._profile_changed()

    # --- tools -------------------------------------------------------------------

    def tools(self) -> list[Tool]:
        job = {"type": "string", "enum": list(JOBS)}

        def only_the_owner_sees_it(arguments: dict[str, Any]) -> bool:
            return False  # the record is the owner's own (ADR 0005): it runs alone

        async def read(arguments: dict[str, Any]) -> str:
            return await self.section(str(arguments.get("job", "")))

        async def save(arguments: dict[str, Any]) -> str:
            return await self.save(
                str(arguments.get("job", "")), str(arguments.get("rule", "")),
                str(arguments.get("mistake", "")), str(arguments.get("replaces", "")),
            )

        async def listing(arguments: dict[str, Any]) -> str:
            return await self.listing(str(arguments.get("job", "")))

        async def profile(arguments: dict[str, Any]) -> str:
            return await self.profile_lines()

        async def forget(arguments: dict[str, Any]) -> str:
            return await self.forget(str(arguments.get("about", "")))

        return [
            Tool(
                "read_lessons",
                "Read the owner's lessons for one job (how they want it done, from their corrections). "
                "Read them before doing that job when the index says there are some.",
                {"type": "object", "properties": {"job": job}, "required": ["job"]},
                read,
            ),
            Tool(
                "save_lesson",
                "Save a lesson about how the owner wants a job done, when they say \"from now on\", "
                "\"always\", \"never\" or \"remember that\", or say yes to \"Should I do that every time?\" "
                "after the same correction a second time. Facts about the owner go to the profile and facts "
                "about a person or project to the notebook instead. Say where you saved it.",
                {
                    "type": "object",
                    "properties": {
                        "job": job,
                        "rule": {"type": "string", "description": "The rule, in the owner's terms."},
                        "mistake": {"type": "string", "description": "A few words on the mistake behind it."},
                        "replaces": {"type": "string", "description": "Words from an earlier rule it contradicts."},
                    },
                    "required": ["job", "rule"],
                },
                save,
                outward=True,
                read_back=lambda a: f"Save a lesson for {job_of(str(a.get('job', '')))}: {a.get('rule', '')}",
                is_outward=only_the_owner_sees_it,
            ),
            Tool(
                "list_lessons",
                "List what Abogi has learned from the owner's corrections, for one job or all of them.",
                {"type": "object", "properties": {"job": job}},
                listing,
            ),
            Tool(
                "list_profile",
                "List the lines of the owner's profile: what Abogi knows about them.",
                {"type": "object", "properties": {}},
                profile,
            ),
            Tool(
                "forget",
                "Remove a lesson or a profile line. With no topic, the last one saved (\"forget that\"); "
                "with a topic, the one that mentions it, or a list to choose from when several do.",
                {"type": "object", "properties": {"about": {"type": "string"}}},
                forget,
                outward=True,
                read_back=lambda a: f"Forget {a.get('about') or 'the last thing saved'}.",
                is_outward=only_the_owner_sees_it,
            ),
        ]


def _rule_of(line: str) -> str:
    match = LINE.match(line)
    return match[2] if match else line


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())
