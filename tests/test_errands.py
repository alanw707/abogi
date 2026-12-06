"""Errands (slice 9): the agent's requests, the runner on the home machine, threads and waiting."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from abogi.channels.discord import Relay, in_errand_thread
from abogi.core.approvals import Approvals
from abogi.core.loop import ToolCall
from abogi.errand_runner import DEAD_PUSH, DENY, ClaudeResult, Runner
from abogi.errands import (
    DONE,
    LIST,
    REQUESTS,
    STOPPED,
    WAITING,
    ErrandDesk,
    ErrandList,
    is_errand_thread,
    opening,
    outcome,
)

NOW = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)
HOME = Path("/home/owner/projects")

PROJECTS = """# Projects

## Corner Shop
- Folder: ~/projects/corner-shop
- Machine: home
- Repository: github.com/example/corner-shop

## Mix Studio
- Folder: ~/projects/mix-studio

## Tea Garden
- Folder: ~/projects/tea-garden

## Field Notes
- Folder: ~/projects/field-notes
- Machine: laptop

## Loose Pages
"""


class Store:
    def __init__(self):
        self.data = {"abogi-notebook-projects": PROJECTS}

    def get(self, name):
        return self.data.get(name)

    def set(self, name, text):
        self.data[name] = text


def desk(store):
    return ErrandDesk(store, clock=lambda: NOW)


def requests(store):
    return json.loads(store.data.get(REQUESTS, "[]"))


# --- the pure rules ---------------------------------------------------------------------


def test_the_last_marker_decides():
    assert outcome("Looked around.\nQUESTION: Which colour?") == ("QUESTION", "Which colour?")
    assert outcome("QUESTION: old\nDone it.\nDONE: Added the test; 12 pass.") == ("DONE", "Added the test; 12 pass.")
    assert outcome("I got distracted.") == ("", "I got distracted.")


def test_the_opening_message_fences_the_session_and_carries_the_rules():
    text = opening("add a test", "## Corner Shop\n- Folder: x", "Lessons for errands:\n- 2026-12-01: Run tests first")
    assert "Do not push" in text and "QUESTION:" in text and "DONE:" in text
    assert "## Corner Shop" in text and "Run tests first" in text
    assert "standing rules" not in opening("x", "", "No lessons for errands yet.")


def test_the_list_round_trips_and_keeps_unknown_fields_out():
    book = ErrandList.parse(json.dumps({"errands": [{"id": "a-1", "project": "A", "job": "j", "folder": "f",
                                                      "future": 1}], "handled": ["r1"]}))
    assert book.errands[0].project == "A" and ErrandList.parse(book.dump()).handled == ["r1"]


# --- the agent's tools ------------------------------------------------------------------


async def test_starting_writes_a_request_with_the_opening_message():
    store = Store()
    with pytest.raises(ValueError, match="No project called 'garden shed'"):
        await desk(store).start("garden shed", "add a test")
    assert requests(store) == []
    reply = await desk(store).start("corner shop", "add a test")
    assert reply == "Starting an errand on Corner Shop: add a test. Its thread will appear in your channel within a minute."
    [request] = requests(store)
    assert (request["kind"], request["project"], request["folder"], request["repo"]) == (
        "start", "Corner Shop", "~/projects/corner-shop", "example/corner-shop")
    assert "add a test" in request["opening"]


async def test_a_laptop_project_or_one_without_a_folder_gets_no_errand():
    store = Store()
    assert "laptop" in await desk(store).start("field notes", "x")
    assert "no folder" in await desk(store).start("loose pages", "x")
    assert requests(store) == []


async def test_one_errand_a_project_and_two_at_a_time():
    store = Store()
    await desk(store).start("corner shop", "one")
    assert "already has an errand" in await desk(store).start("corner shop", "two")
    await desk(store).start("mix studio", "one")
    assert "Two errands are already running" in await desk(store).start("tea garden", "one")


async def test_handled_requests_are_pruned_when_the_agent_writes():
    store = Store()
    await desk(store).start("corner shop", "one")
    first = requests(store)[0]["id"]
    store.data[LIST] = json.dumps({"errands": [], "handled": [first]})
    await desk(store).start("mix studio", "one")
    assert [r["project"] for r in requests(store)] == ["Mix Studio"]


async def test_the_pull_request_is_held_with_its_read_back():
    store = Store()
    store.data[LIST] = json.dumps({"errands": [{"id": "corner-shop-1", "project": "Corner Shop", "job": "add a test",
                                                "folder": "f", "repo": "example/corner-shop",
                                                "branch": "abogi/add-a-test", "state": DONE}], "handled": []})
    tools = {t.name: t for t in desk(store).tools()}
    assert tools["open_pull_request"].outward and tools["open_pull_request"].is_outward is None
    assert await tools["open_pull_request"].read_back({"project": "corner shop"}) == (
        "Push branch abogi/add-a-test and open a pull request to main in example/corner-shop.")
    for name in ("start_errand", "carry_on", "stop_errand", "drop_errand"):
        assert await tools[name].outward_call({"project": "x"}) is False  # the errand's own work runs alone
    assert "Corner Shop: add a test (done, branch abogi/add-a-test)" in await desk(store).listing()


# --- the runner -------------------------------------------------------------------------


class Shell:
    def __init__(self, failing=()):
        self.calls = []
        self.failing = set(failing)

    async def __call__(self, args, cwd=None):
        self.calls.append(args)
        joined = " ".join(args)
        if any(f in joined for f in self.failing):
            return 1, "fatal: not a git repository"
        if args[-2:] == ["get-url", "origin"]:
            return 0, "https://github.com/example/corner-shop.git\n"
        if args[:3] == ["gh", "pr", "create"]:
            return 0, "https://github.com/example/corner-shop/pull/7\n"
        if args[:3] == ["gh", "pr", "list"]:
            return 0, "1\n"
        return 0, ""


class Claude:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []

    async def __call__(self, prompt, cwd, session, timeout):
        self.calls.append((prompt, cwd, session, timeout))
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply


class Threads:
    def __init__(self):
        self.posts = []
        self.archived = []

    async def create(self, name):
        return "t1"

    async def post(self, thread, text):
        self.posts.append(text)

    async def archive(self, thread):
        self.archived.append(thread)


def runner(store, claude, shell=None, *, owner_active=lambda folder: None, spoken=None):
    return Runner(store, shell or Shell(), claude, Threads(), home=HOME, owner_active=owner_active,
                  speak=(spoken.append if spoken is not None else lambda text: None))


async def settle(run):
    await asyncio.gather(*run._tasks.values(), return_exceptions=True)


def book(store):
    return ErrandList.parse(store.data[LIST])


async def started(claude, *, shell=None, owner_active=lambda folder: None, spoken=None):
    store = Store()
    await desk(store).start("corner shop", "add a test")
    run = runner(store, claude, shell, owner_active=owner_active, spoken=spoken)
    await run.step(NOW)
    await settle(run)
    return store, run


async def test_a_start_copies_the_project_fences_it_and_runs_claude():
    shell = Shell()
    claude = Claude(ClaudeResult("Added it.\nDONE: Added the test; 12 pass.", "s-1"))
    store, run = await started(claude, shell=shell)
    copy = str(HOME / ".errands" / "corner-shop-1")
    assert ["git", "clone", "--quiet", "--local", str(Path("~/projects/corner-shop").expanduser()), copy] in shell.calls
    assert ["git", "-C", copy, "checkout", "--quiet", "-b", "abogi/add-a-test"] in shell.calls
    assert ["git", "-C", copy, "remote", "set-url", "--push", "origin", DEAD_PUSH] in shell.calls
    prompt, cwd, session, timeout = claude.calls[0]
    assert cwd == copy and session == "" and timeout == 30 * 60 and "add a test" in prompt
    [errand] = book(store).errands
    assert (errand.state, errand.session, errand.remote) == (DONE, "s-1", "https://github.com/example/corner-shop.git")
    assert run._threads.posts[-1].startswith("Done: Added the test; 12 pass.")
    assert requests(store) and book(store).handled == [requests(store)[0]["id"]]


def test_the_deny_rules_cover_pushing_and_the_network():
    for rule in ("Bash(git push:*)", "Bash(gh:*)", "Bash(curl:*)", "Bash(ssh:*)", "Bash(npm publish:*)"):
        assert rule in DENY


async def test_a_question_waits_on_the_owner_and_is_spoken():
    spoken = []
    store, run = await started(Claude(ClaudeResult("QUESTION: Which test file?", "s-1")), spoken=spoken)
    assert book(store).errands[0].state == WAITING
    assert run._threads.posts[-1] == "Question: Which test file?"
    assert spoken == ["The Corner Shop errand asks: Which test file?"]


async def test_carry_on_resumes_the_same_session_with_the_answer():
    claude = Claude(ClaudeResult("QUESTION: Which file?", "s-1"), ClaudeResult("DONE: Done.", "s-1"))
    store, run = await started(claude)
    await desk(store).simple("carry_on", "corner shop", "tests/test_shop.py")
    await run.step(NOW + timedelta(minutes=1))
    await settle(run)
    assert claude.calls[1][0] == "tests/test_shop.py" and claude.calls[1][2] == "s-1"
    assert book(store).errands[0].state == DONE


async def test_no_marker_an_error_or_the_cap_stops_it_once():
    for reply, words in (
        (ClaudeResult("I wandered off.", "s-1"), "without a question or a report"),
        (ClaudeResult("", "s-1", "rate limited"), "The session failed: rate limited"),
        (TimeoutError(), "worked for 30 minutes"),
    ):
        store, run = await started(Claude(reply))
        errand = book(store).errands[0]
        assert errand.state == STOPPED and words in errand.note


async def test_a_folder_that_is_not_a_repository_gets_no_errand():
    claude = Claude()
    store, run = await started(claude, shell=Shell(failing=["rev-parse"]))
    assert book(store).errands[0].state == STOPPED and "not a git repository" in book(store).errands[0].note
    assert claude.calls == []


async def test_the_owners_busy_session_is_asked_about_first():
    claude = Claude(ClaudeResult("DONE: ok", "s-1"))
    store, run = await started(claude, owner_active=lambda folder: NOW - timedelta(minutes=5))
    errand = book(store).errands[0]
    assert errand.state == WAITING and errand.confirm and "active 5 minutes ago" in errand.note
    assert claude.calls == []
    await desk(store).simple("carry_on", "corner shop")
    await run.step(NOW + timedelta(minutes=1))
    await settle(run)
    assert len(claude.calls) == 1 and book(store).errands[0].state == DONE


async def test_stop_cancels_the_run_and_keeps_the_branch():
    gate = asyncio.Event()

    class Slow:
        async def __call__(self, prompt, cwd, session, timeout):
            await gate.wait()

    store = Store()
    await desk(store).start("corner shop", "add a test")
    run = runner(store, Slow())
    await run.step(NOW)
    await desk(store).simple("stop", "corner shop")
    await run.step(NOW + timedelta(minutes=1))
    await settle(run)
    errand = book(store).errands[0]
    assert errand.state == STOPPED and "Branch abogi/add-a-test is kept" in errand.note


async def test_a_restart_marks_working_errands_stopped_and_says_so():
    store = Store()
    store.data[LIST] = json.dumps({"errands": [{"id": "corner-shop-1", "project": "Corner Shop", "job": "j",
                                                "folder": "f", "state": "working", "thread": "t1"}], "handled": []})
    run = runner(store, Claude())
    await run.step(NOW)
    assert book(store).errands[0].state == STOPPED
    assert "restarted" in run._threads.posts[0]


async def test_the_approved_pull_request_pushes_by_address_and_opens_it():
    shell = Shell()
    store, run = await started(Claude(ClaudeResult("DONE: Added the test.", "s-1")), shell=shell)
    await desk(store).simple("pull_request", "corner shop")
    await run.step(NOW + timedelta(minutes=1))
    copy = str(HOME / ".errands" / "corner-shop-1")
    assert ["git", "-C", copy, "push", "https://github.com/example/corner-shop.git",
            "abogi/add-a-test:abogi/add-a-test"] in shell.calls
    create = next(c for c in shell.calls if c[:3] == ["gh", "pr", "create"])
    assert create[3:5] == ["--repo", "example/corner-shop"] and "--head" in create
    assert book(store).errands[0].pull_request == "https://github.com/example/corner-shop/pull/7"


async def test_a_merged_branch_is_cleaned_up_the_next_day():
    shell = Shell()
    store, run = await started(Claude(ClaudeResult("DONE: ok", "s-1")), shell=shell)
    await run.step(NOW + timedelta(days=1))
    errand = book(store).errands[0]
    assert errand.state == "cleared" and errand.copy == ""
    assert ["rm", "-rf", str(HOME / ".errands" / "corner-shop-1")] in shell.calls
    assert run._threads.archived == ["t1"]


async def test_the_briefing_names_waiting_errands_and_stale_copies_once():
    store, run = await started(Claude(ClaudeResult("QUESTION: Which file?", "s-1")))
    assert await run.briefing_lines(NOW) == ["The Corner Shop errand is waiting on you: Which file?"]
    data = json.loads(store.data[LIST])
    data["errands"][0]["state"] = STOPPED
    store.data[LIST] = json.dumps(data)
    later = runner(store, Claude(), Shell(failing=["gh pr list"]))
    lines = await later.briefing_lines(NOW + timedelta(days=15))
    assert len(lines) == 1 and "unmerged for two weeks" in lines[0]
    assert await later.briefing_lines(NOW + timedelta(days=16)) == []


# --- threads and the day-long wait ----------------------------------------------------------


def test_thread_messages_are_accepted_and_marked():
    relay = Relay(agent=None, owner_id=1, own_channel=50)
    assert relay.accepts(1, False, False, False, channel_id=77, parent_id=50)
    assert not relay.accepts(1, False, False, False, channel_id=77, parent_id=60)
    text = in_errand_thread("Corner Shop", "Abogi, approve")
    assert text == "(In the errand thread for Corner Shop.) Abogi, approve" and is_errand_thread(text)


def test_a_step_held_in_an_errand_thread_waits_a_day():
    now = [0.0]
    approvals = Approvals(clock=lambda: now[0])
    call = ToolCall("c1", "open_pull_request", "{}")
    approvals.hold("thread", call, "Push it.", ttl=24 * 3600)
    approvals.hold("main", call, "Push it.")
    now[0] = 3600.0
    assert approvals.take("main") is None
    assert approvals.take("thread").read_back == "Push it."


# --- handoffs (slice 10) ----------------------------------------------------------------

from datetime import date  # noqa: E402

from abogi.errand_runner import codex_result  # noqa: E402
from abogi.handoffs import Status, find_status, gate_line, parse_status, release_of  # noqa: E402


def test_status_lines_are_read_and_gates_are_dated():
    status = parse_status("# Release\n- Stage: preproduction\nNext gate: approve the visuals\n"
                          "Gate date: 2026-12-20\nDone: no\n")
    assert status == Status("preproduction", "approve the visuals", date(2026, 12, 20), False)
    assert parse_status("nothing here") is None
    today = date(2026, 12, 5)
    assert gate_line("r1", status, today) == "r1: approve the visuals, 15 days before 2026-12-20."
    assert "may have failed" in gate_line("r1", status, date(2026, 12, 21))
    assert "can't tell" in gate_line("r1", None, today)
    assert gate_line("r1", parse_status("Stage: out\nNext gate: none\nDone: yes"), today) == ""


def test_codex_events_give_the_thread_the_last_message_and_failures():
    out = "\n".join([
        json.dumps({"type": "thread.started", "thread_id": "th-1"}),
        json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "first"}}),
        json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "QUESTION: Which cap?"}}),
        "not json",
    ])
    assert codex_result(out, "", 0) == ClaudeResult("QUESTION: Which cap?", "th-1", "")
    failed = codex_result(json.dumps({"type": "turn.failed", "error": {"message": "usage limit"}}), "", 1, "th-0")
    assert (failed.session, failed.error) == ("th-0", "usage limit")


def handoff_store(tmp_path):
    plans, studio = tmp_path / "plans", tmp_path / "studio"
    (plans / "release-1").mkdir(parents=True)
    (plans / "release-1" / "HANDOFF.md").write_text("old")
    (studio / "releases" / "release-2").mkdir(parents=True)
    store = Store()
    store.data["abogi-notebook-projects"] = (
        f"# Projects\n\n## Planner\n- Folder: {plans}\n- Handoff: {plans}\n- Hands to: Studio\n\n"
        f"## Studio\n- Folder: {studio}\n- Workspace: in place\n- Tool: codex\n"
    )
    return store, plans, studio


async def test_a_new_handoff_is_offered_once_and_starts_a_stage_in_place_on_yes(tmp_path):
    store, plans, studio = handoff_store(tmp_path)
    spoken, posted = [], []

    async def post(text):
        posted.append(text)

    codex = Claude(ClaudeResult("Rendering in the background.\nQUESTION: Approve the visuals in v.png?", "th-1"))
    claude = Claude()
    shell = Shell()
    run = Runner(store, shell, claude, Threads(), home=HOME, speak=spoken.append, codex=codex, post=post)
    await run.step(NOW)
    assert spoken == [] and book(store).offers() == []  # present at start: not news

    (plans / "release-2").mkdir()
    (plans / "release-2" / "HANDOFF-video.md").write_text("Approved: tracks. Needs the owner first: visuals.")
    await run.step(NOW)
    await run.step(NOW)
    [offer] = book(store).offers()
    assert (offer["release"], offer["from"], offer["to"]) == ("release-2", "Planner", "Studio")
    assert len(spoken) == 1 and "release-2" in spoken[0] and posted == spoken
    assert "Handoff ready: release-2" in (await run.handoff_lines(NOW))[0]
    assert "Handoff waiting for your yes: release-2" in await desk(store).listing()

    tools = {t.name: t for t in desk(store).tools()}
    assert tools["start_handoff"].is_outward({}) is False  # the owner's yes is the approval
    assert "release-2 in Studio" in await tools["start_handoff"].run({"release": "release 2"})
    await run.step(NOW)
    await settle(run)
    [errand] = book(store).errands
    assert (errand.project, errand.release, errand.in_place, errand.tool) == ("Studio", "release-2", True, "codex")
    assert errand.copy == str(studio) and errand.state == WAITING and errand.session == "th-1"
    assert not any(c[:2] == ["git", "clone"] for c in shell.calls) and claude.calls == []
    prompt, cwd, _, _ = codex.calls[0]
    assert cwd == str(studio) and "Needs the owner first: visuals." in prompt and "STATUS.md" in prompt
    assert book(store).offers() == []

    (studio / "releases" / "release-2" / "STATUS.md").write_text("Stage: preproduction\nNext gate: approve visuals\n"
                                                                 "Gate date: 2026-12-08\nDone: no\n")
    assert "release-2: approve visuals, 3 days before 2026-12-08." in await run.briefing_lines(NOW)
    await run._pull_request(errand, NOW)
    assert "for you to push" in run._threads.posts[-1]


def test_releases_are_named_by_their_folder():
    watched = Path("/w")
    assert release_of(Path("/w/r1/HANDOFF.md"), watched) == "r1"
    assert release_of(Path("/w/HANDOFF-r2.md"), watched) == "HANDOFF-r2"


def test_status_is_found_a_few_levels_down(tmp_path):
    (tmp_path / "a" / "b" / "r1").mkdir(parents=True)
    (tmp_path / "a" / "b" / "r1" / "STATUS.md").write_text("Stage: x")
    assert find_status(tmp_path, "r1") == tmp_path / "a" / "b" / "r1" / "STATUS.md"
    assert find_status(tmp_path, "r9") is None


# --- errands through Hermes (slice 11) ----------------------------------------------------

from abogi.errand_runner import DiscordHermes  # noqa: E402
from abogi.errands import WORKING  # noqa: E402


def laptop_store():
    store = Store()
    store.data["abogi-notebook-projects"] = PROJECTS.replace(
        "- Machine: laptop\n", "- Machine: laptop\n- Discord: #field-notes\n")
    return store


class FakeHermes:
    def __init__(self):
        self.posts = []
        self.waiting = []

    async def post(self, channel, text):
        self.posts.append((channel, text))
        return "c9", f"m{len(self.posts)}"

    async def replies(self, channel_id, after):
        out, self.waiting = self.waiting, []
        return out


async def test_a_laptop_errand_is_held_and_read_back_as_a_message_to_hermes():
    store = laptop_store()
    tools = {t.name: t for t in desk(store).tools()}
    start = tools["start_errand"]
    args = {"project": "field notes", "job": "update the readme"}
    assert await start.is_outward(args) is True
    assert await start.read_back(args) == "Post to Hermes in #field-notes: update the readme"
    assert await start.is_outward({"project": "corner shop", "job": "x"}) is False
    assert "Asking Hermes in #field-notes" in await start.run(args)
    [request] = requests(store)
    assert (request["project"], request["hermes"]) == ("Field Notes", "field-notes")
    assert "no Discord channel" in await desk(Store()).start("field notes", "x")



async def test_the_owner_can_send_one_errand_to_the_other_machine():
    store = laptop_store()
    store.data["abogi-notebook-projects"] = store.data["abogi-notebook-projects"].replace(
        "- Machine: home\n", "- Machine: home\n- Discord: #corner-shop\n")
    start = {t.name: t for t in desk(store).tools()}["start_errand"]
    there = {"project": "corner shop", "job": "try the new theme", "machine": "laptop"}
    assert await start.is_outward(there) is True  # a message to Hermes is always held
    assert await start.read_back(there) == "Post to Hermes in #corner-shop: try the new theme"
    assert "Asking Hermes in #corner-shop" in await start.run(there)
    here = {"project": "field notes", "job": "fix the index", "machine": "home"}
    assert await start.is_outward(here) is False
    assert await start.read_back(here) == "Start an errand on field notes: fix the index"
    assert "Starting an errand on Field Notes" in await start.run(here)
    first, second = requests(store)
    assert (first["project"], first["hermes"]) == ("Corner Shop", "corner-shop")
    assert (second["project"], second.get("hermes", ""), second["folder"]) == ("Field Notes", "", "~/projects/field-notes")
    nowhere = {"project": "mix studio", "job": "x", "machine": "laptop"}
    assert "no Discord channel" in await start.run(nowhere)
    assert len(requests(store)) == 2

async def test_hermes_errands_post_wait_for_the_reply_and_do_not_count_toward_sessions():
    store = laptop_store()
    await desk(store).start("corner shop", "one")
    await desk(store).start("mix studio", "one")
    assert "Asking Hermes" in await desk(store).start("field notes", "update the readme")
    hermes, spoken = FakeHermes(), []
    claude = Claude(ClaudeResult("QUESTION: a?", "s1"), ClaudeResult("QUESTION: b?", "s2"))
    run = Runner(store, Shell(), claude, Threads(), home=HOME, speak=spoken.append, hermes=hermes)
    await run.step(NOW)
    await settle(run)
    errand = book(store).latest("Field Notes")
    assert hermes.posts == [("field-notes", "update the readme")]
    assert (errand.state, errand.channel_id, errand.last_post) == (WORKING, "c9", "m1")
    assert len([e for e in book(store).errands if not e.hermes]) == 2

    hermes.waiting = ["Which branch should I use?"]
    await run.step(NOW)
    errand = book(store).latest("Field Notes")
    assert errand.state == WAITING and "Which branch" in errand.note and "Hermes replied" in spoken[-1]

    await run._carry_on(run._book.latest("Field Notes"), "main", NOW)
    assert hermes.posts[-1] == ("field-notes", "main")
    hermes.waiting = ["Done: the readme is updated."]
    await run.step(NOW)
    assert book(store).latest("Field Notes").state == DONE

    await run._pull_request(run._book.latest("Field Notes"), NOW)
    assert any("no branch here" in p for p in run._threads.posts)


async def test_no_reply_in_two_hours_stops_it_and_no_hermes_id_posts_nothing():
    store = laptop_store()
    await desk(store).start("field notes", "update the readme")
    hermes = FakeHermes()
    run = Runner(store, Shell(), Claude(), Threads(), home=HOME, hermes=hermes)
    await run.step(NOW)
    await run.step(NOW + timedelta(hours=2, minutes=1))
    errand = book(store).latest("Field Notes")
    assert errand.state == STOPPED and "No reply from Hermes" in errand.note

    store = laptop_store()
    await desk(store).start("field notes", "update the readme")
    run = Runner(store, Shell(), Claude(), Threads(), home=HOME)
    await run.step(NOW)
    errand = book(store).latest("Field Notes")
    assert errand.state == STOPPED and "ABOGI_HERMES_ID" in errand.note


async def test_a_restart_leaves_a_hermes_errand_waiting_for_its_reply():
    store = laptop_store()
    store.data[LIST] = json.dumps({"errands": [{"id": "f-1", "project": "Field Notes", "job": "j", "folder": "",
                                                "state": "working", "hermes": "field-notes", "channel_id": "c9",
                                                "last_post": "m1"}], "handled": []})
    run = Runner(store, Shell(), Claude(), Threads(), home=HOME, hermes=FakeHermes())
    assert (await run.book()).errands[0].state == "working"


async def test_only_hermess_own_messages_count_as_its_reply():
    calls = []

    async def fetch(path, params, *, method="GET", body=None):
        calls.append((method, path, params, body))
        if method == "POST":
            return {"id": "500"}
        return [
            {"id": "503", "author": {"id": "77"}, "content": "second"},
            {"id": "502", "author": {"id": "11"}, "content": "someone else"},
            {"id": "501", "author": {"id": "77"}, "content": "first"},
        ]

    class Connector:
        _fetch = staticmethod(fetch)

        async def _channel(self, server, channel):
            return {}, {"id": "c9", "name": channel}

    hermes = DiscordHermes(Connector(), "77")
    assert await hermes.post("field-notes", "hello") == ("c9", "500")
    assert calls[0][3]["allowed_mentions"] == {"parse": []}
    assert await hermes.replies("c9", "500") == ["first", "second"]
    assert calls[1][2] == {"after": "500", "limit": 20}
