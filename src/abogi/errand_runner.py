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
    ) -> None:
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
            restarted = [e for e in self._book.errands if e.state == WORKING]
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
            if self._cleaned != now.date():
                self._cleaned = now.date()
                await self._clean_up(now)

    async def _handle(self, request: dict[str, Any], now: datetime) -> None:
        kind, project = request.get("kind"), str(request.get("project", ""))
        if kind == "start":
            await self._start(request, now)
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
            started=now.isoformat(timespec="minutes"), updated=now.isoformat(timespec="minutes"),
        )
        active = book.active()
        if any(_same(e.project, project) for e in active) or len(active) >= MAX_ACTIVE:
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
        await self._say(errand, f"Starting on: {errand.job}\nWorking copy {errand.copy}, branch {errand.branch}.")
        self._run(errand, errand.opening or errand.job, now)

    # --- running -----------------------------------------------------------------

    def _run(self, errand: Errand, prompt: str, now: datetime) -> None:
        errand.state, errand.note, errand.updated = WORKING, "", now.isoformat(timespec="minutes")
        self._tasks[errand.id] = asyncio.get_running_loop().create_task(self._session(errand, prompt))

    async def _session(self, errand: Errand, prompt: str) -> None:
        try:
            result = await self._claude(prompt, errand.copy, errand.session, self._run_limit)
        except TimeoutError:
            await self._ended(errand, STOPPED, "It worked for 30 minutes and stopped. Say carry on to continue.")
            return
        except asyncio.CancelledError:
            return  # stopped by the owner; `_stop` already reported
        except Exception as error:  # noqa: BLE001 - reported once, not retried
            await self._ended(errand, STOPPED, f"The session failed ({type(error).__name__}: {error}).")
            return
        if result.session:
            errand.session = result.session
        if result.error:
            await self._ended(errand, STOPPED, f"The session failed: {result.error[:300]}")
            return
        kind, body = outcome(result.text)
        if kind == "QUESTION":
            await self._ended(errand, WAITING, body)
            self._speak(f"The {errand.project} errand asks: {body}")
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
            if errand.thread:
                await self._threads.post(errand.thread, text)
        except Exception as error:  # noqa: BLE001 - the list still has it
            logger.warning("Posting in the errand thread failed: %s: %s", type(error).__name__, error)

    # --- the owner's words ---------------------------------------------------------

    async def _carry_on(self, errand: Errand, text: str, now: datetime) -> None:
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
