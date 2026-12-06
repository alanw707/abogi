"""Errands: work Abogi does for the owner in a coding session it owns (slice 9).

The hosted agent cannot reach the home machine, so the two meet in the
Profile's store:

- the agent writes **requests** (`abogi-errand-requests`): start, carry on,
  stop, drop, and the approved pull request;
- the Discord bot on the home machine (`abogi.errand_runner`) does the work
  and writes the **errand list** (`abogi-errands`), with the ids of the
  requests it has handled.

Each document has one writer, except that the agent prunes requests the list
marks handled. Starting, carrying on, stopping and dropping are the errand's
own work, which stays on the home machine, so they run alone (ADR 0005).
Pushing and opening a pull request is one outward step, held for approval.
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, fields
from datetime import UTC, datetime
from typing import Any

from abogi.core.loop import Tool

LIST = "abogi-errands"
REQUESTS = "abogi-errand-requests"
REQUESTED, WORKING, WAITING, STOPPED, DONE, CLEARED = "requested", "working", "waiting", "stopped", "done", "cleared"
ACTIVE = (REQUESTED, WORKING, WAITING)
MAX_ACTIVE = 2
KEEP_HANDLED = 100
THREAD_MARK = "(In the errand thread for "
STATE_WORDS = {
    REQUESTED: "starting",
    WORKING: "working",
    WAITING: "waiting on you",
    STOPPED: "stopped",
    DONE: "done",
    CLEARED: "cleared",
}
MARKER = re.compile(r"^\s*(QUESTION|DONE):\s*", re.MULTILINE)


@dataclass
class Errand:
    id: str
    project: str
    job: str
    folder: str
    repo: str = ""  # owner/name, for the pull request
    branch: str = ""
    copy: str = ""  # the separate working copy
    remote: str = ""  # the real push address, used only for an approved push
    session: str = ""
    state: str = REQUESTED
    thread: str = ""
    note: str = ""  # the question, the report, or why it stopped
    pull_request: str = ""
    started: str = ""
    updated: str = ""
    confirm: bool = False  # waiting for "carry on" because the owner's own session was busy
    opening: str = ""
    stale_named: bool = False
    release: str = ""  # a stage errand's release (slice 10)
    in_place: bool = False  # works in the project's own folder, not a copy
    tool: str = ""  # claude (the default) or codex
    hermes: str = ""  # a laptop project's Discord channel: the errand is a message to Hermes (slice 11)
    channel_id: str = ""
    last_post: str = ""  # the id of Abogi's latest message to Hermes; replies come after it

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Errand:
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def line(self) -> str:
        text = f"- {self.project}: {self.job} ({STATE_WORDS.get(self.state, self.state)}"
        if self.branch:
            text += f", branch {self.branch}"
        text += ")"
        if self.note and self.state in (WAITING, STOPPED, DONE):
            text += f" {self.note}"
        if self.pull_request:
            text += f" Pull request: {self.pull_request}"
        return text


@dataclass
class ErrandList:
    errands: list[Errand] = field(default_factory=list)
    handled: list[str] = field(default_factory=list)
    handoffs: list[dict[str, str]] = field(default_factory=list)  # offers to start a next stage
    seen: list[str] = field(default_factory=list)  # handoff documents already offered or present at start
    primed: list[str] = field(default_factory=list)  # watched folders whose existing documents are marked seen

    @classmethod
    def parse(cls, raw: str | None) -> ErrandList:
        try:
            data = json.loads(raw or "{}")
        except ValueError:
            return cls()
        return cls(
            [Errand.from_dict(e) for e in data.get("errands", [])], list(data.get("handled", [])),
            list(data.get("handoffs", [])), list(data.get("seen", [])), list(data.get("primed", [])),
        )

    def dump(self) -> str:
        return json.dumps({
            "errands": [asdict(e) for e in self.errands], "handled": self.handled[-KEEP_HANDLED:],
            "handoffs": self.handoffs[-KEEP_HANDLED:], "seen": self.seen[-KEEP_HANDLED * 5:],
            "primed": self.primed,
        })

    def offers(self) -> list[dict[str, str]]:
        from abogi.handoffs import OFFERED

        return [h for h in self.handoffs if h.get("state") == OFFERED]

    def active(self) -> list[Errand]:
        return [e for e in self.errands if e.state in ACTIVE]

    def sessions(self) -> list[Errand]:
        """Active errands that are sessions on the home machine; Hermes's do not count toward the limit."""
        return [e for e in self.active() if not e.hermes]

    def latest(self, project: str) -> Errand | None:
        mine = [e for e in self.errands if _same(e.project, project) and e.state != CLEARED]
        return mine[-1] if mine else None

    def by_thread(self, thread: str) -> Errand | None:
        return next((e for e in self.errands if e.thread and e.thread == thread), None)


def _same(a: str, b: str) -> bool:
    return re.sub(r"[^a-z0-9]", "", a.lower()) == re.sub(r"[^a-z0-9]", "", b.lower())


def slug(text: str, limit: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit].rstrip("-") or "errand"


def outcome(text: str) -> tuple[str, str]:
    """("QUESTION" | "DONE" | "", the text after the last marker, or the whole reply)."""
    found = list(MARKER.finditer(text))
    if not found:
        return "", text.strip()
    last = found[-1]
    return last.group(1), text[last.end():].strip()


def opening(job: str, entry: str, lessons: str) -> str:
    """The first message of an errand's session (spec decision 9)."""
    parts = [
        f"Abogi, the owner's assistant, has started this session to do one job: {job}",
        "Work only in this folder, on the current branch. Read, edit, run tests and commit as you go. "
        "Do not push, open pull requests, deploy, or touch a live site, database or money: the owner "
        "approves those separately, and pushing is blocked here.",
        "End every reply with one of these, on its own line:\n"
        "QUESTION: <what you need from the owner> - when you cannot go on without them.\n"
        "DONE: <what changed, which tests ran and passed, what you could not do> - when the job is finished.",
    ]
    if entry.strip():
        parts.append(f"The project's notebook entry:\n{entry.strip()}")
    if lessons.strip() and not lessons.startswith("No lessons"):
        parts.append(f"The owner's standing rules for errands:\n{lessons.strip()}")
    return "\n\n".join(parts)


def thread_mark(project: str) -> str:
    return f"{THREAD_MARK}{project}.)"


def is_errand_thread(text: str) -> bool:
    return text.lstrip().startswith(THREAD_MARK)


# --- the hosted agent's side -----------------------------------------------------------


class ErrandDesk:
    """The agent's tools over the store: it writes requests and reads the list."""

    def __init__(self, store: Any, *, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._store = store
        self._clock = clock

    async def _list(self) -> ErrandList:
        return ErrandList.parse(await asyncio.to_thread(self._store.get, LIST))

    async def _requests(self) -> list[dict[str, Any]]:
        try:
            data = json.loads(await asyncio.to_thread(self._store.get, REQUESTS) or "[]")
        except ValueError:
            return []
        return data if isinstance(data, list) else []

    async def request(self, kind: str, project: str, **extra: Any) -> None:
        handled = set((await self._list()).handled)
        pending = [r for r in await self._requests() if r.get("id") not in handled]
        pending.append({
            "id": uuid.uuid4().hex, "kind": kind, "project": project,
            "at": self._clock().isoformat(timespec="seconds"), **extra,
        })
        await asyncio.to_thread(self._store.set, REQUESTS, json.dumps(pending))

    async def _pending(self) -> list[dict[str, Any]]:
        handled = set((await self._list()).handled)
        return [r for r in await self._requests() if r.get("id") not in handled]

    async def _entry(self, name: str) -> Any:
        from abogi.notebook import PROJECTS, Notebook, find

        found, nearest = find(await Notebook(self._store).entries(PROJECTS), name)
        if not found:
            hint = f" The closest: {', '.join(nearest)}." if nearest else ""
            raise ValueError(f"No project called {name!r} in the notebook.{hint}")
        if len(found) > 1:
            raise ValueError("Which one? " + ", ".join(e.name for e in found))
        return found[0]

    async def start(self, project: str, job: str, machine: str = "") -> str:
        """`machine` ("home" or "laptop") is the owner's word for this one errand; the notebook's Machine otherwise."""
        job = " ".join(job.split())
        if not job:
            return "Say what the errand is for."
        entry = await self._entry(project)
        machine = (machine.strip() or entry.fields.get("Machine", "home")).strip().lower()
        if machine == "laptop":
            return await self._start_hermes(entry, job)
        if machine and machine != "home":
            return f"{entry.name} lives on the {machine}; errands run on the home machine or through Hermes."
        folder = entry.fields.get("Folder", "").strip()
        if not folder:
            return f"The notebook has no folder for {entry.name}. Add one first."
        book = await self._list()
        pending = [r for r in await self._pending() if r.get("kind") == "start"]
        busy = {e.project for e in book.active()} | {r["project"] for r in pending}
        if any(_same(name, entry.name) for name in busy):
            return f"{entry.name} already has an errand. Say carry on, or stop it first."
        sessions = {e.project for e in book.sessions()} | {r["project"] for r in pending if not r.get("hermes")}
        if len(sessions) >= MAX_ACTIVE:
            return f"Two errands are already running ({', '.join(sorted(sessions))}). One must finish or stop first."
        from abogi.lessons import Lessons

        lessons = await Lessons(self._store).section("errands")
        repo = entry.fields.get("Repository", "").strip().removeprefix("https://").removeprefix("github.com/")
        await self.request(
            "start", entry.name, job=job, folder=folder, repo=repo,
            opening=opening(job, entry.render(), lessons),
        )
        return f"Starting an errand on {entry.name}: {job}. Its thread will appear in your channel within a minute."

    async def _start_hermes(self, entry: Any, job: str) -> str:
        channel = entry.fields.get("Discord", "").strip().lstrip("#")
        if not channel:
            return f"{entry.name} is on the laptop and its notebook entry has no Discord channel, so I can't reach Hermes for it."
        book = await self._list()
        pending = [r for r in await self._pending() if r.get("kind") == "start"]
        if any(_same(name, entry.name) for name in {e.project for e in book.active()} | {r["project"] for r in pending}):
            return f"{entry.name} already has an errand. Say carry on, or stop it first."
        await self.request("start", entry.name, job=job, hermes=channel)
        return f"Asking Hermes in #{channel}: {job}. I'll tell you when it replies."

    async def laptop_channel(self, project: str, machine: str = "") -> str:
        """The Discord channel when the project's errand goes to Hermes, else empty.

        A `machine` the owner named for a new errand decides; without one, the
        project's latest errand does, then the notebook's Machine."""
        machine = machine.strip().lower()
        try:
            if not machine:
                errand = (await self._list()).latest(project)
                if errand is not None and errand.hermes:
                    return errand.hermes
            entry = await self._entry(project)
        except ValueError:
            return ""
        if (machine or entry.fields.get("Machine", "").strip().lower()) != "laptop":
            return ""
        return entry.fields.get("Discord", "").strip().lstrip("#")

    async def simple(self, kind: str, project: str, text: str = "") -> str:
        book = await self._list()
        errand = book.latest(project) or book.latest((await self._entry(project)).name)
        if errand is None:
            return f"There is no errand for {project}."
        await self.request(kind, errand.project, text=text)
        return {
            "carry_on": (f"Posting that to Hermes in #{errand.hermes}." if errand.hermes
                         else f"Passing that to the {errand.project} errand."),
            "stop": f"Stopping the {errand.project} errand; its branch is kept.",
            "drop": f"Dropping the {errand.project} errand and its working copy.",
            "pull_request": f"Pushing {errand.branch} and opening the pull request for {errand.project}.",
        }[kind]

    async def start_handoff(self, release: str) -> str:
        offers = (await self._list()).offers()
        if release.strip():
            offers = [h for h in offers if _same(h.get("release", ""), release) or release.lower() in h.get("release", "").lower()]
        if not offers:
            return "No handoff is waiting to start." if not release.strip() else f"No handoff for {release} is waiting."
        if len(offers) > 1:
            return "Which release? " + ", ".join(h.get("release", "") for h in offers)
        offer = offers[0]
        await self.request("handoff", offer.get("to", ""), handoff=offer.get("id", ""))
        return (f"Starting the next stage of {offer.get('release')} in {offer.get('to')}. "
                "Its thread will appear in your channel within a minute.")

    async def listing(self) -> str:
        book = await self._list()
        lines = [e.line() for e in book.errands if e.state != CLEARED]
        lines += [f"- Handoff waiting for your yes: {h.get('release')} from {h.get('from')} to {h.get('to')}"
                  for h in book.offers()]
        lines += [f"- {r['project']}: {r.get('job') or r['kind']} (asked for, not picked up yet)"
                  for r in await self._pending() if r.get("kind") == "start"]
        return "\n".join(lines) if lines else "No errands."

    async def pull_request_read_back(self, project: str) -> str:
        book = await self._list()
        errand = book.latest(project)
        if errand is None or not errand.branch:
            return f"Push the {project} errand's branch and open a pull request (there is no such errand yet)."
        return f"Push branch {errand.branch} and open a pull request to main in {errand.repo or errand.project}."

    def tools(self) -> list[Tool]:
        project = {"type": "string", "description": "The project's name, as the owner said it."}

        def runs_alone(arguments: dict[str, Any]) -> bool:
            return False  # the errand's own work stays on the home machine (ADR 0005)

        async def to_hermes(arguments: dict[str, Any]) -> bool:
            # An errand on the laptop is a message to Hermes: it reaches another agent, so it is held,
            # whether the notebook puts the project there or the owner named the laptop for this one.
            return bool(await self.laptop_channel(str(arguments.get("project", "")), str(arguments.get("machine", ""))))

        async def start_read_back(a: dict[str, Any]) -> str:
            channel = await self.laptop_channel(str(a.get("project", "")), str(a.get("machine", "")))
            if channel:
                return f"Post to Hermes in #{channel}: {a.get('job', '')}"
            return f"Start an errand on {a.get('project', '')}: {a.get('job', '')}"

        async def carry_on_read_back(a: dict[str, Any]) -> str:
            channel = await self.laptop_channel(str(a.get("project", "")))
            if channel:
                return f"Post to Hermes in #{channel}: {a.get('message') or 'carry on'}"
            return f"Carry on the {a.get('project', '')} errand."

        def schema(*required: str, **extra: Any) -> dict[str, Any]:
            return {"type": "object", "properties": {"project": project, **extra}, "required": ["project", *required]}

        async def start(a: dict[str, Any]) -> str:
            return await self.start(str(a.get("project", "")), str(a.get("job", "")), str(a.get("machine", "")))

        async def listing(a: dict[str, Any]) -> str:
            return await self.listing()

        def simple(kind: str) -> Callable[[dict[str, Any]], Any]:
            async def run(a: dict[str, Any]) -> str:
                return await self.simple(kind, str(a.get("project", "")), str(a.get("message", "")))

            return run

        async def handoff(a: dict[str, Any]) -> str:
            return await self.start_handoff(str(a.get("release", "")))

        async def read_back(a: dict[str, Any]) -> str:
            return await self.pull_request_read_back(str(a.get("project", "")))

        return [
            Tool(
                "start_errand",
                "Put a coding session to work on one job in one of the owner's projects, on the home machine, "
                "in its own copy and branch. It works alone, asks in its own thread when it needs the owner, "
                "and reports when done. Use it when the owner says to work on something, or when a project "
                "report shows a clear next step and the owner agrees. For a project on the laptop the errand "
                "is a message to Hermes in the project's Discord channel, posted after the owner's approval, "
                "and Abogi reports Hermes's reply. The owner can name the machine for one errand (\"do it on "
                "the laptop\"): the laptop sends it to Hermes in the project's channel, home runs it here.",
                schema(
                    "job",
                    job={"type": "string", "description": "What to do, in the owner's words."},
                    machine={"type": "string", "enum": ["home", "laptop"], "description":
                             "Only when the owner names where this errand runs; otherwise leave it out and "
                             "the notebook's Machine decides."},
                ),
                start,
                outward=True,
                read_back=start_read_back,
                is_outward=to_hermes,
            ),
            Tool(
                "start_handoff",
                "Start the next stage from a handoff document Abogi offered (\"a new handoff is ready\"), "
                "when the owner says yes or to start it. The stage runs as an errand in the receiving project.",
                {"type": "object", "properties": {"release": {"type": "string", "description": ""
                    "The release named in the offer; empty when only one is waiting."}}},
                handoff,
                outward=True,
                read_back=lambda a: f"Start the next stage of {a.get('release') or 'the waiting handoff'}.",
                is_outward=runs_alone,
            ),
            Tool(
                "errands",
                "List the errands: project, job, state (working, waiting on the owner, stopped, done), branch, "
                "and the question or report. Use it for \"what are you working on?\".",
                {"type": "object", "properties": {}},
                listing,
            ),
            Tool(
                "carry_on",
                "Send the owner's answer or \"carry on\" to a project's errand, which resumes its session.",
                schema(message={"type": "string", "description": "The owner's answer; empty for carry on."}),
                simple("carry_on"),
                outward=True,
                read_back=carry_on_read_back,
                is_outward=to_hermes,
            ),
            Tool(
                "stop_errand",
                "Stop a project's errand at once, when the owner says to stop work on it. The branch is kept.",
                schema(),
                simple("stop"),
                outward=True,
                read_back=lambda a: f"Stop the {a.get('project', '')} errand.",
                is_outward=runs_alone,
            ),
            Tool(
                "drop_errand",
                "Remove a finished or stopped errand's working copy, when the owner says to drop it.",
                schema(),
                simple("drop"),
                outward=True,
                read_back=lambda a: f"Drop the {a.get('project', '')} errand and its working copy.",
                is_outward=runs_alone,
            ),
            Tool(
                "open_pull_request",
                "Push a finished errand's branch and open a pull request for the owner to review. "
                "Needs the owner's approval.",
                schema(),
                simple("pull_request"),
                outward=True,
                read_back=read_back,
            ),
        ]
