"""The home machine's side of errands: the Discord bot runs them (slice 9).

Every 30 seconds the bot calls `Runner.step()`, which picks up the agent's
requests from the store and acts on them; each session runs as a background
task. The bot is the only writer of the errand list.

Fences, in code rather than in the session's instructions:

- the work happens in a separate copy (`git clone --local`), whose push
  address is dead, so a push from the session fails even if a deny rule
  misses it; the owner's own folder is never touched;
- Claude Code runs with deny rules for pushing, GitHub, network and
  publishing commands, and without an API key, so it uses the plan login;
- a run stops after 30 minutes; nothing is retried on its own.

The seams (`Shell`, `Claude`, `Threads`) let the rules be tested without git,
Claude or Discord.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol

from abogi.errands import (
    CLEARED,
    DONE,
    LIST,
    MAX_ACTIVE,
    REQUESTS,
    STOPPED,
    WAITING,
    WORKING,
    Errand,
    ErrandList,
    _same,
    outcome,
    slug,
)

logger = logging.getLogger("abogi.errands")

RUN_LIMIT = 30 * 60.0  # seconds of work before an errand stops and reports
OWNER_BUSY = timedelta(minutes=15)
STALE_AFTER = timedelta(days=14)
DEAD_PUSH = "no-push://abogi-errands-push-only-after-approval"
DENY = (
    "Bash(git push:*)", "Bash(gh:*)", "Bash(ssh:*)", "Bash(scp:*)", "Bash(curl:*)", "Bash(wget:*)",
    "Bash(az:*)", "Bash(docker push:*)", "Bash(npm publish:*)", "Bash(pnpm publish:*)",
    "Bash(yarn publish:*)", "Bash(twine:*)", "Bash(uv publish:*)", "Bash(cargo publish:*)",
    "WebFetch",
)
SECRET_KEYS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


@dataclass(frozen=True)
class ClaudeResult:
    text: str
    session: str
    error: str = ""


class Shell(Protocol):
    async def __call__(self, args: list[str], cwd: str | None = None) -> tuple[int, str]: ...


class Claude(Protocol):
    async def __call__(self, prompt: str, cwd: str, session: str, timeout: float) -> ClaudeResult: ...


class Threads(Protocol):
    async def create(self, name: str) -> str: ...
    async def post(self, thread: str, text: str) -> None: ...
    async def archive(self, thread: str) -> None: ...


class Hermes(Protocol):
    async def post(self, channel: str, text: str) -> tuple[str, str]: ...  # (channel id, message id)
    async def replies(self, channel_id: str, after: str) -> list[str]: ...  # Hermes's, oldest first


HERMES_WAIT = timedelta(hours=2)


class Runner:
    def __init__(
        self,
        store: Any,
        shell: Shell,
        claude: Claude,
        threads: Threads,
        *,
        home: Path,
        owner_active: Callable[[str], datetime | None] = lambda folder: None,
        speak: Callable[[str], None] = lambda text: None,
        run_limit: float = RUN_LIMIT,
        codex: Claude | None = None,
        post: Callable[[str], Awaitable[None]] | None = None,
        hermes: Hermes | None = None,
    ) -> None:
        self._hermes = hermes
        self._codex = codex
        self._post = post
        self._store = store
        self._shell = shell
        self._claude = claude
        self._threads = threads
        self._home = home
        self._owner_active = owner_active
        self._speak = speak
        self._run_limit = run_limit
        self._book: ErrandList | None = None
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._lock = asyncio.Lock()
        self._cleaned: date | None = None

    # --- the list --------------------------------------------------------------

    async def book(self) -> ErrandList:
        if self._book is None:
            self._book = ErrandList.parse(await asyncio.to_thread(self._store.get, LIST))
            restarted = [e for e in self._book.errands if e.state == WORKING and not e.hermes]
            for errand in restarted:  # the session died with the old process
                errand.state, errand.note = STOPPED, "The bot restarted during the work. Say carry on to resume."
            if restarted:
                await self._save()
                for errand in restarted:
                    await self._say(errand, errand.note)
        return self._book

    async def _save(self) -> None:
        assert self._book is not None
        await asyncio.to_thread(self._store.set, LIST, self._book.dump())

    def project_for_thread(self, thread: str) -> str:
        errand = self._book.by_thread(thread) if self._book else None
        return errand.project if errand else ""

    # --- each step -------------------------------------------------------------

    async def step(self, now: datetime) -> None:
        async with self._lock:
            book = await self.book()
            try:
                requests = json.loads(await asyncio.to_thread(self._store.get, REQUESTS) or "[]")
            except ValueError:
                requests = []
            for request in requests:
                if not isinstance(request, dict) or request.get("id") in book.handled:
                    continue
                book.handled.append(request["id"])
                try:
                    await self._handle(request, now)
                except Exception as error:  # noqa: BLE001 - one bad request must not stop the rest
                    logger.warning("Errand request %s failed: %s: %s", request.get("kind"), type(error).__name__, error)
                await self._save()
            try:
                await self._hear_hermes(now)
            except Exception as error:  # noqa: BLE001 - tried again next step
                logger.warning("Reading Hermes's replies failed: %s: %s", type(error).__name__, error)
            try:
                await self._watch(now)
            except Exception as error:  # noqa: BLE001 - the errands still run
                logger.warning("Watching for handoffs failed: %s: %s", type(error).__name__, error)
            if self._cleaned != now.date():
                self._cleaned = now.date()
                await self._clean_up(now)

    async def _handle(self, request: dict[str, Any], now: datetime) -> None:
        kind, project = request.get("kind"), str(request.get("project", ""))
        if kind == "start":
            await self._start(request, now)
            return
        if kind == "handoff":
            await self._start_stage(str(request.get("handoff", "")), now)
            return
        errand = self._book.latest(project) if self._book else None
        if errand is None:
            logger.info("No errand for %s; request %s ignored.", project, kind)
            return
        if kind == "carry_on":
            await self._carry_on(errand, str(request.get("text") or ""), now)
        elif kind == "stop":
            await self._stop(errand, "Stopped at your word.", now)
        elif kind == "drop":
            await self._drop(errand, now)
        elif kind == "pull_request":
            await self._pull_request(errand, now)

    # --- starting ----------------------------------------------------------------

    async def _start(self, request: dict[str, Any], now: datetime) -> None:
        book = self._book
        assert book is not None
        project, job = str(request["project"]), str(request.get("job", ""))
        errand = Errand(
            id=f"{slug(project, 30)}-{sum(1 for e in book.errands if _same(e.project, project)) + 1}",
            project=project, job=job, folder=os.path.expanduser(str(request.get("folder", ""))),
            repo=str(request.get("repo", "")), opening=str(request.get("opening", "")),
            release=str(request.get("release", "")), in_place=bool(request.get("in_place")),
            tool=str(request.get("tool", "")), hermes=str(request.get("hermes", "")),
            started=now.isoformat(timespec="minutes"), updated=now.isoformat(timespec="minutes"),
        )
        active = book.active()
        if errand.hermes:
            if any(_same(e.project, project) for e in active):
                logger.info("Errand on %s refused: one a project.", project)
                return
            book.errands.append(errand)
            await self._ask_hermes(errand, job, now)
            return
        if any(_same(e.project, project) for e in active) or len(book.sessions()) >= MAX_ACTIVE:
            logger.info("Errand on %s refused: limits.", project)
            return
        book.errands.append(errand)
        errand.thread = await self._threads.create(f"{project}: {job}"[:90])
        code, _ = await self._shell(["git", "-C", errand.folder, "rev-parse", "--is-inside-work-tree"])
        if code != 0:
            await self._finish(errand, STOPPED, f"{errand.folder} is not a git repository, so there is no "
                               "separate copy to work in and no way to undo. No errand started.", now)
            return
        busy = self._owner_active(Path(errand.folder).name)
        if busy is not None and now - busy < OWNER_BUSY:
            minutes = max(1, int((now - busy).total_seconds() // 60))
            errand.confirm = True
            await self._finish(errand, WAITING, f"Your own session in {Path(errand.folder).name} was active "
                               f"{minutes} minutes ago. Say carry on to start a second one anyway.", now)
            return
        await self._launch(errand, now)

    async def _launch(self, errand: Errand, now: datetime) -> None:
        errand.confirm = False
        if errand.in_place and not errand.copy:
            # The project's real folder (its assets are not in git): no copy, no branch of Abogi's, no push address
            # to change. Pushing is still refused: deny rules for Claude, the sandbox's closed network for Codex.
            errand.copy = errand.folder
            _, branch = await self._shell(["git", "-C", errand.folder, "branch", "--show-current"])
            errand.branch = branch.strip()
        if not errand.copy:
            errand.branch = f"abogi/{slug(errand.job)}"
            copy = self._home / ".errands" / errand.id
            code, out = await self._shell(["git", "clone", "--quiet", "--local", errand.folder, str(copy)])
            if code != 0:
                await self._finish(errand, STOPPED, f"Could not copy the project: {out.strip()[:200]}", now)
                return
            errand.copy = str(copy)
            _, remote = await self._shell(["git", "-C", errand.folder, "remote", "get-url", "origin"])
            errand.remote = remote.strip()
            steps = [["git", "-C", errand.copy, "checkout", "--quiet", "-b", errand.branch]]
            if errand.remote:
                steps.append(["git", "-C", errand.copy, "remote", "set-url", "origin", errand.remote])
            steps.append(["git", "-C", errand.copy, "remote", "set-url", "--push", "origin", DEAD_PUSH])
            for args in steps:
                code, out = await self._shell(args)
                if code != 0:
                    await self._finish(errand, STOPPED, f"Could not prepare the copy: {out.strip()[:200]}", now)
                    return
        where = "In its own folder" if errand.in_place else "Working copy"
        await self._say(errand, f"Starting on: {errand.job}\n{where} {errand.copy}, branch {errand.branch}.")
        self._run(errand, errand.opening or errand.job, now)

    # --- running -----------------------------------------------------------------

    def _run(self, errand: Errand, prompt: str, now: datetime) -> None:
        errand.state, errand.note, errand.updated = WORKING, "", now.isoformat(timespec="minutes")
        self._tasks[errand.id] = asyncio.get_running_loop().create_task(self._session(errand, prompt))

    async def _session(self, errand: Errand, prompt: str) -> None:
        try:
            tool = self._claude
            if errand.tool == "codex":
                if self._codex is None:
                    await self._ended(errand, STOPPED, "This project's errands use Codex, which is not set up here.")
                    return
                tool = self._codex
            result = await tool(prompt, errand.copy, errand.session, self._run_limit)
        except TimeoutError:
            await self._ended(errand, STOPPED, "It worked for 30 minutes and stopped. Say carry on to continue.")
            return
        except asyncio.CancelledError:
            return  # stopped by the owner; `_stop` already reported
        except Exception as error:  # noqa: BLE001 - reported once, not retried
            await self._ended(errand, STOPPED, f"The session failed ({type(error).__name__}: {error}).")
            return
        if result.session and result.session != errand.session:
            errand.session = result.session
            if errand.tool == "codex":  # only one of you should talk to it at a time
                await self._say(errand, f"To open this session yourself: cd {errand.copy} && "
                                f"codex resume {errand.session}")
        if result.error:
            await self._ended(errand, STOPPED, f"The session failed: {result.error[:300]}")
            return
        kind, body = outcome(result.text)
        if kind == "QUESTION":
            await self._ended(errand, WAITING, body)
            self._speak(f"The {errand.project} errand asks: {body}")
        elif kind == "DONE" and errand.in_place:
            await self._ended(errand, DONE, body)
        elif kind == "DONE":
            await self._ended(errand, DONE, body + f"\n\nSay \"open the pull request\" to push {errand.branch} "
                              "and open it, after your approval.")
        else:
            await self._ended(errand, STOPPED, "It stopped without a question or a report. Its last words: "
                              + body[-400:])

    async def _ended(self, errand: Errand, state: str, note: str) -> None:
        async with self._lock:
            await self._finish(errand, state, note, datetime.now().astimezone())

    async def _finish(self, errand: Errand, state: str, note: str, now: datetime) -> None:
        errand.state, errand.note, errand.updated = state, note, now.isoformat(timespec="minutes")
        await self._save()
        label = {WAITING: "Question", DONE: "Done", STOPPED: "Stopped"}.get(state, state)
        await self._say(errand, f"{label}: {note}")

    async def _say(self, errand: Errand, text: str) -> None:
        try:
            if errand.thread or errand.hermes:  # a Hermes errand has no thread: it posts in your channel
                await self._threads.post(errand.thread, text)
        except Exception as error:  # noqa: BLE001 - the list still has it
            logger.warning("Posting in the errand thread failed: %s: %s", type(error).__name__, error)

    # --- the owner's words ---------------------------------------------------------

    async def _carry_on(self, errand: Errand, text: str, now: datetime) -> None:
        if errand.hermes:
            await self._ask_hermes(errand, text or "Carry on.", now)
            return
        if errand.state == WORKING:
            await self._say(errand, "Still working; I will pass that on when it next stops.")
            return
        if errand.confirm or not errand.copy:
            await self._launch(errand, now)
            return
        self._run(errand, text or "Carry on.", now)
        await self._save()

    async def _stop(self, errand: Errand, why: str, now: datetime) -> None:
        task = self._tasks.pop(errand.id, None)
        if task is not None and not task.done():
            task.cancel()
        where = f" Branch {errand.branch} is kept in {errand.copy}." if errand.copy else ""
        await self._finish(errand, STOPPED, why + where, now)

    async def _drop(self, errand: Errand, now: datetime) -> None:
        if errand.state == WORKING:
            await self._stop(errand, "Stopped to drop it.", now)
        await self._remove_copy(errand)
        errand.state, errand.note = CLEARED, "Dropped at your word."
        await self._save()
        await self._say(errand, "Dropped: the working copy is removed.")
        await self._archive(errand)

    async def _pull_request(self, errand: Errand, now: datetime) -> None:
        if errand.hermes:
            await self._say(errand, f"Hermes did the {errand.project} errand on the laptop; there is no branch here.")
            return
        if errand.in_place:
            await self._say(errand, f"This stage works in {errand.folder} itself; its commits are on your branch "
                            f"{errand.branch} there, for you to push.")
            return
        if errand.state not in (DONE, STOPPED) or not errand.copy or not errand.remote:
            await self._say(errand, "There is nothing to push yet.")
            return
        code, out = await self._shell(["git", "-C", errand.copy, "push", errand.remote, f"{errand.branch}:{errand.branch}"])
        if code != 0:
            await self._say(errand, f"The push failed: {out.strip()[:300]}")
            return
        args = ["gh", "pr", "create", "--head", errand.branch, "--base", "main", "--title", errand.job,
                "--body", f"From an Abogi errand.\n\n{errand.note.split(chr(10) + chr(10))[0]}"]
        if errand.repo:
            args[3:3] = ["--repo", errand.repo]
        code, out = await self._shell(args, cwd=errand.copy)
        if code != 0:
            await self._say(errand, f"Pushed {errand.branch}, but opening the pull request failed: {out.strip()[:300]}")
            return
        errand.pull_request = out.strip().splitlines()[-1] if out.strip() else ""
        errand.state = DONE
        await self._save()
        await self._say(errand, f"Pull request opened: {errand.pull_request}")

    # --- Hermes, for projects on the laptop (slice 11) -----------------------------

    async def _ask_hermes(self, errand: Errand, text: str, now: datetime) -> None:
        """Post the approved message in the project's channel; Hermes's reply is read on later steps."""
        if self._hermes is None:
            await self._finish(errand, STOPPED, "Set ABOGI_HERMES_ID (Hermes's Discord user id) so I can "
                               "tell its reply from other messages. Nothing was posted.", now)
            return
        try:
            errand.channel_id, errand.last_post = await self._hermes.post(errand.hermes, text)
        except Exception as error:  # noqa: BLE001 - reported, not retried
            await self._finish(errand, STOPPED, f"Posting to #{errand.hermes} failed ({type(error).__name__}: "
                               f"{error}).", now)
            return
        errand.state, errand.note, errand.updated = WORKING, "", now.isoformat(timespec="minutes")
        await self._save()
        await self._say(errand, f"Asked Hermes in #{errand.hermes}: {text}")

    async def _hear_hermes(self, now: datetime) -> None:
        assert self._book is not None
        if self._hermes is None:
            return
        for errand in [e for e in self._book.errands if e.hermes and e.state == WORKING and e.channel_id]:
            replies = await self._hermes.replies(errand.channel_id, errand.last_post)
            if replies:
                reply = "\n\n".join(replies).strip()
                asks = reply.rstrip().endswith("?")
                await self._finish(errand, WAITING if asks else DONE, f"Hermes replied: {reply[:1500]}", now)
                self._speak(f"Hermes replied about {errand.project}: {reply[:300]}")
            elif errand.updated and now - datetime.fromisoformat(errand.updated) >= HERMES_WAIT:
                await self._finish(errand, STOPPED, "No reply from Hermes in two hours. Say carry on to ask again.", now)

    # --- handoffs (slice 10) ------------------------------------------------------

    async def _projects(self) -> list[Any]:
        from abogi.notebook import PROJECTS, Notebook

        return await Notebook(self._store).entries(PROJECTS)

    async def _watch(self, now: datetime) -> None:
        """Offer each new handoff document once; those present when watching starts are only marked seen."""
        from abogi.handoffs import OFFERED, find_handoffs, release_of

        book = self._book
        assert book is not None
        changed = False
        for entry in await self._projects():
            watched, to = entry.fields.get("Handoff", "").strip(), entry.fields.get("Hands to", "").strip()
            if not watched or not to:
                continue
            folder = Path(os.path.expanduser(watched))
            found = await asyncio.to_thread(find_handoffs, folder)
            fresh = [p for p in found if str(p) not in book.seen]
            book.seen += [str(p) for p in fresh]
            changed = changed or bool(fresh)
            if str(folder) not in book.primed:
                book.primed.append(str(folder))
                changed = True
                continue  # documents already there when watching began are not news
            for path in fresh:
                release = release_of(path, folder)
                offer = {"id": slug(f"{release}-{len(book.handoffs) + 1}", 60), "release": release,
                         "from": entry.name, "to": to, "path": str(path), "state": OFFERED,
                         "at": now.isoformat(timespec="minutes")}
                book.handoffs.append(offer)
                text = (f"A new handoff from {entry.name} is ready: {release}. Start the next stage in {to}? "
                        "Say start it, or leave it.")
                await self._announce(text)
        if changed:
            await self._save()

    async def _announce(self, text: str) -> None:
        self._speak(text)
        try:
            if self._post is not None:
                await self._post(text)
        except Exception as error:  # noqa: BLE001 - the board and the list still show it
            logger.warning("Posting a handoff offer failed: %s: %s", type(error).__name__, error)

    async def _start_stage(self, handoff: str, now: datetime) -> None:
        from abogi.handoffs import OFFERED, STARTED, stage_opening
        from abogi.lessons import Lessons
        from abogi.notebook import find

        book = self._book
        assert book is not None
        offer = next((h for h in book.handoffs if h.get("id") == handoff and h.get("state") == OFFERED), None)
        if offer is None:
            logger.info("Handoff %s is not waiting; request ignored.", handoff)
            return
        found, _ = find(await self._projects(), offer["to"])
        entry = found[0] if len(found) == 1 else None
        folder = entry.fields.get("Folder", "").strip() if entry else ""
        machine = entry.fields.get("Machine", "home").strip().lower() if entry else ""
        if entry is None or not folder or machine not in ("", "home"):
            await self._announce(f"I cannot start {offer['release']}: {offer['to']} needs one notebook entry "
                                 "with a Folder on the home machine.")
            return
        try:
            text = await asyncio.to_thread(Path(offer["path"]).read_text, encoding="utf-8")
        except OSError as error:
            await self._announce(f"I cannot read the handoff for {offer['release']} ({type(error).__name__}).")
            return
        lessons = await Lessons(self._store).section("errands")
        repo = entry.fields.get("Repository", "").strip().removeprefix("https://").removeprefix("github.com/")
        offer["state"] = STARTED
        await self._start({
            "project": entry.name, "job": f"{offer['release']}: the stage in the handoff", "folder": folder,
            "repo": repo, "release": offer["release"],
            "in_place": entry.fields.get("Workspace", "").strip().lower() == "in place",
            "tool": entry.fields.get("Tool", "").strip().lower(),
            "opening": stage_opening(offer["release"], offer["path"], text, entry.render(), lessons),
        }, now)
        if not any(e.release == offer["release"] and e.state != CLEARED for e in book.errands):
            offer["state"] = OFFERED  # refused by the limits: it stays on offer
            await self._announce(f"{entry.name} already has an errand, or two are running; "
                                 f"{offer['release']} waits until one finishes.")

    async def handoff_lines(self, now: datetime) -> list[str]:
        """Offers waiting for the owner's yes, and each stage's next gate from its STATUS.md."""
        from abogi.handoffs import find_status, gate_line, parse_status

        book = await self.book()
        lines = [f"Handoff ready: {h['release']} from {h['from']} to {h['to']} (say start it)" for h in book.offers()]
        for errand in [e for e in book.errands if e.release and e.state != CLEARED]:
            path = await asyncio.to_thread(find_status, Path(errand.folder), errand.release)
            status = None
            if path is not None:
                status = parse_status(await asyncio.to_thread(path.read_text, encoding="utf-8"))
            line = gate_line(errand.release, status, now.date())
            if line:
                lines.append(line)
        return lines

    # --- clean-up ----------------------------------------------------------------

    async def _clean_up(self, now: datetime) -> None:
        assert self._book is not None
        for errand in [e for e in self._book.errands if e.copy and e.state in (DONE, STOPPED)]:
            if await self._merged(errand):
                await self._remove_copy(errand)
                errand.state, errand.note = CLEARED, "Merged; the working copy is removed."
                await self._save()
                await self._archive(errand)

    async def _merged(self, errand: Errand) -> bool:
        if not errand.repo or not errand.branch:
            return False
        code, out = await self._shell(["gh", "pr", "list", "--repo", errand.repo, "--head", errand.branch,
                                       "--state", "merged", "--json", "number", "--jq", "length"])
        return code == 0 and out.strip() not in ("", "0")

    async def _remove_copy(self, errand: Errand) -> None:
        copy = Path(errand.copy) if errand.copy else None
        if copy is not None and (self._home / ".errands") in copy.parents:  # never anything else
            await self._shell(["rm", "-rf", str(copy)])
        errand.copy = ""

    async def _archive(self, errand: Errand) -> None:
        try:
            if errand.thread:
                await self._threads.archive(errand.thread)
        except Exception as error:  # noqa: BLE001
            logger.info("Archiving the errand thread failed: %s", type(error).__name__)

    # --- the briefing ------------------------------------------------------------

    async def briefing_lines(self, now: datetime) -> list[str]:
        """Errands waiting on the owner, and copies unmerged for 14 days (named once)."""
        async with self._lock:
            book = await self.book()
            lines = [f"The {e.project} errand is waiting on you: {e.note}" for e in book.errands if e.state == WAITING]
            stale = [
                e for e in book.errands
                if e.copy and e.state in (DONE, STOPPED) and not e.stale_named and e.started
                and now - datetime.fromisoformat(e.started) >= STALE_AFTER
            ]
            for errand in stale:
                errand.stale_named = True
                lines.append(f"The {errand.project} errand's branch {errand.branch} has been unmerged for two weeks; "
                             "say drop it or open the pull request.")
            if stale:
                await self._save()
        try:
            lines += await self.handoff_lines(now)
        except Exception as error:  # noqa: BLE001 - the briefing goes out without them
            logger.warning("Reading release status failed: %s: %s", type(error).__name__, error)
        return lines


# --- the real seams ------------------------------------------------------------------


async def run_shell(args: list[str], cwd: str | None = None) -> tuple[int, str]:
    process = await asyncio.create_subprocess_exec(
        *args, cwd=cwd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT
    )
    out, _ = await process.communicate()
    return process.returncode or 0, out.decode(errors="replace")


async def run_claude(prompt: str, cwd: str, session: str, timeout: float) -> ClaudeResult:
    """One turn of `claude -p`, fenced (see the module notes)."""
    args = ["claude", "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits"]
    if session:
        args += ["--resume", session]
    # Print mode cannot ask, so commands must be allowed up front; the deny rules win over it.
    args += ["--allowedTools", "Bash", "--disallowedTools", *DENY]
    env = {k: v for k, v in os.environ.items() if k not in SECRET_KEYS}
    process = await asyncio.create_subprocess_exec(
        *args, cwd=cwd, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(), timeout)
    except (TimeoutError, asyncio.CancelledError):
        process.kill()
        await process.wait()
        raise
    try:
        data = json.loads(out or b"{}")
    except ValueError:
        return ClaudeResult("", "", f"unreadable output: {err.decode(errors='replace')[:200]}")
    error = ""
    if data.get("is_error") or process.returncode:
        error = str(data.get("result") or err.decode(errors="replace"))[:300] or f"exit {process.returncode}"
    return ClaudeResult(str(data.get("result") or ""), str(data.get("session_id") or ""), error)


async def run_codex(prompt: str, cwd: str, session: str, timeout: float) -> ClaudeResult:
    """One turn of `codex exec`: its sandbox may write only in the folder and has no network, so it cannot
    push; no API key is passed, so it uses the plan login."""
    args = ["codex", "exec"]
    if session:
        args += ["resume", session]
    args += ["--json", "--skip-git-repo-check", "-c", "sandbox_mode=\"workspace-write\"",
             "-c", "approval_policy=\"never\"", prompt]
    env = {k: v for k, v in os.environ.items() if k not in (*SECRET_KEYS, "OPENAI_API_KEY", "CODEX_API_KEY")}
    process = await asyncio.create_subprocess_exec(
        *args, cwd=cwd, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(), timeout)
    except (TimeoutError, asyncio.CancelledError):
        process.kill()
        await process.wait()
        raise
    return codex_result(out.decode(errors="replace"), err.decode(errors="replace"), process.returncode or 0, session)


def codex_result(out: str, err: str, code: int, session: str = "") -> ClaudeResult:
    """Read `codex exec --json` events: the thread id, the last agent message, and any failure."""
    text, error = "", ""
    for line in out.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type", "")
        if kind == "thread.started":
            session = str(event.get("thread_id") or session)
        elif kind == "item.completed" and (event.get("item") or {}).get("type") == "agent_message":
            text = str(event["item"].get("text") or "")
        elif kind in ("turn.failed", "error"):
            error = str((event.get("error") or {}).get("message") or event.get("message") or kind)
    if code and not error:
        error = err.strip()[:300] or f"exit {code}"
    return ClaudeResult(text, session, error[:300])


class DiscordHermes:
    """Hermes in a project's channel: Abogi's post, and replies told apart by Hermes's own user id."""

    def __init__(self, connector: Any, hermes_id: str) -> None:
        self._connector = connector
        self._hermes_id = hermes_id

    async def post(self, channel: str, text: str) -> tuple[str, str]:
        _, found = await self._connector._channel("", channel)
        made = await self._connector._fetch(
            f"/channels/{found['id']}/messages", {}, method="POST",
            body={"content": text[:2000], "allowed_mentions": {"parse": []}},  # no one is tagged
        )
        return str(found["id"]), str(made["id"])

    async def replies(self, channel_id: str, after: str) -> list[str]:
        messages = await self._connector._fetch(f"/channels/{channel_id}/messages", {"after": after, "limit": 20})
        mine = [m for m in messages if str((m.get("author") or {}).get("id")) == self._hermes_id]
        return [str(m.get("content") or "") for m in sorted(mine, key=lambda m: int(m["id"]))]


class DiscordThreads:
    """Errand threads under Abogi's channel; to the owner's DMs while the channel is not private."""

    def __init__(self, fetch: Callable[..., Awaitable[Any]], channel: str, poster: Any) -> None:
        self._fetch = fetch
        self._channel = channel
        self._poster = poster

    async def _private(self) -> bool:
        return bool((await self._poster.privacy()).private)

    async def create(self, name: str) -> str:
        if not await self._private():
            return ""
        made = await self._fetch(
            f"/channels/{self._channel}/threads", {}, method="POST",
            body={"name": name, "type": 11, "auto_archive_duration": 10080},
        )
        return str(made["id"])

    async def post(self, thread: str, text: str) -> None:
        from abogi.connectors.discord import split_message

        if not thread or not await self._private():
            await self._poster.deliver(text)
            return
        for piece in split_message(text):
            await self._fetch(f"/channels/{thread}/messages", {}, method="POST",
                              body={"content": piece, "allowed_mentions": {"parse": []}})

    async def archive(self, thread: str) -> None:
        await self._fetch(f"/channels/{thread}", {}, method="PATCH", body={"archived": True})


def owner_activity(folder_name: str) -> datetime | None:
    """When the owner's own newest session in that folder was last active, from the local logs."""
    from abogi.sessions import recent_sessions, session_dirs

    now = datetime.now().astimezone()
    for session in recent_sessions(session_dirs(), now):
        if session.project == folder_name:
            return datetime.fromisoformat(session.active)
    return None
