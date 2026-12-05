import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest

from abogi.channels.unasked import FiredToday, Outbox, Unasked
from abogi.connectors.notion import (
    BUSY,
    SHARE_HINT,
    NotionConnector,
    NotionError,
    build_notion_connector,
    database_id,
    http_fetch,
    schema_from,
)
from abogi.core.loop import run_turn

TODAY = date(2026, 12, 4)
SOURCE = "ds-1"

# A made-up task database: a status with a Complete group, tags and a due date.
STATUS_PROPERTIES = {
    "Task": {"type": "title"},
    "Stage": {
        "type": "status",
        "status": {
            "options": [
                {"id": "a", "name": "Not started"},
                {"id": "b", "name": "Waiting for reply"},
                {"id": "c", "name": "Finished"},
            ],
            "groups": [
                {"name": "To-do", "option_ids": ["a"]},
                {"name": "In progress", "option_ids": ["b"]},
                {"name": "Complete", "option_ids": ["c"]},
            ],
        },
    },
    "Labels": {"type": "multi_select", "multi_select": {"options": [{"name": "shop"}, {"name": "studio"}]}},
    "When": {"type": "date"},
    "Notes": {"type": "rich_text"},
}

SELECT_PROPERTIES = {
    "Name": {"type": "title"},
    "Status": {"type": "select", "select": {"options": [{"name": "Open"}, {"name": "Done"}]}},
    "Tags": {"type": "multi_select", "multi_select": {"options": []}},
    "Due": {"type": "date"},
}


def row(title, stage="Not started", labels=(), when="", edited="2026-12-01T10:00:00.000Z"):
    return {
        "url": f"https://www.notion.so/{title.replace(' ', '-')}",
        "last_edited_time": edited,
        "properties": {
            "Task": {"type": "title", "title": [{"plain_text": title}]},
            "Stage": {"type": "status", "status": {"name": stage}},
            "Labels": {"type": "multi_select", "multi_select": [{"name": n} for n in labels]},
            "When": {"type": "date", "date": {"start": when} if when else None},
        },
    }


class FakeNotion:
    """Routes calls like the REST API; records every one."""

    def __init__(self, rows=(), properties=STATUS_PROPERTIES, sources=1):
        self.rows = list(rows)
        self.properties = properties
        self.sources = sources
        self.calls = []

    async def __call__(self, path, *, method="GET", body=None, retry=True):
        self.calls.append((method, path, body, retry))
        if path == "/search":
            return {"results": [{"id": f"ds-{i + 1}", "title": [{"plain_text": f"List {i + 1}"}]}
                                for i in range(self.sources)]}
        if path.startswith("/databases/"):
            return {"data_sources": [{"id": SOURCE}]}
        if path == f"/data_sources/{SOURCE}":
            return {"properties": self.properties}
        if path.endswith("/query"):
            return {"results": self.rows, "has_more": False}
        if path == "/pages":
            return {"url": "https://www.notion.so/new"}
        raise AssertionError(path)


def notion(fake, database=""):
    return NotionConnector(fake, database, today=lambda: TODAY)


# --- finding the database and its shape ---------------------------------------------


async def test_the_one_database_the_connection_sees_is_the_task_database():
    fake = FakeNotion()
    source, schema = await notion(fake).source()
    assert source == SOURCE and schema.title == "Task"
    assert fake.calls[0][:2] == ("POST", "/search")


async def test_several_databases_ask_for_the_variable_and_name_them():
    with pytest.raises(NotionError, match="ABOGI_NOTION_TASKS.*") as error:
        await notion(FakeNotion(sources=2)).source()
    assert "List 1, List 2" in str(error.value)


async def test_a_database_url_in_the_variable_wins_over_search():
    fake = FakeNotion()
    url = "https://www.notion.so/team/Tasks-0123456789abcdef0123456789abcdef?v=1"
    await notion(fake, url).source()
    assert fake.calls[0][1] == "/databases/01234567-89ab-cdef-0123-456789abcdef"
    assert not any(path == "/search" for _, path, _, _ in fake.calls)


def test_a_variable_that_is_not_a_database_says_so():
    with pytest.raises(NotionError, match="not a Notion database"):
        database_id("my tasks")


def test_fields_are_found_by_type_not_by_name():
    schema = schema_from(STATUS_PROPERTIES)
    assert (schema.title, schema.status, schema.tags, schema.due) == ("Task", "Stage", "Labels", "When")
    assert schema.done == {"Finished"}
    assert schema.waiting == "Waiting for reply"
    assert schema.in_progress == {"Waiting for reply"}


def test_a_select_named_status_stands_in_for_a_status_property():
    schema = schema_from(SELECT_PROPERTIES)
    assert (schema.status, schema.status_kind, schema.done, schema.waiting) == ("Status", "select", {"Done"}, "")


# --- reading ---------------------------------------------------------------------------


async def test_open_tasks_skip_done_and_sort_by_due_date_then_last_edited():
    fake = FakeNotion([
        row("no date, old", edited="2026-11-01T00:00:00.000Z"),
        row("finished", stage="Finished", when="2026-12-01"),
        row("no date, new", edited="2026-12-03T00:00:00.000Z"),
        row("later", when="2026-12-20"),
        row("sooner", when="2026-12-05"),
    ])
    text = await notion(fake).list_tasks()
    assert [line.split(" (")[0] for line in text.splitlines()] == [
        "- sooner", "- later", "- no date, new", "- no date, old",
    ]
    query = next(body for method, path, body, _ in fake.calls if path.endswith("/query"))
    assert query["filter"] == {"and": [{"property": "Stage", "status": {"does_not_equal": "Finished"}}]}


async def test_a_line_gives_status_due_date_and_tags():
    fake = FakeNotion([row("Send the quote", labels=("shop",), when="2026-12-12")])
    assert await notion(fake).list_tasks() == "- Send the quote (Not started; due Sat Dec 12; tags: shop)"


async def test_narrowing_by_tag_asks_notion_for_it():
    fake = FakeNotion([row("Fix the logo", labels=("studio",))])
    await notion(fake).list_tasks(tag="studio")
    query = next(body for _, path, body, _ in fake.calls if path.endswith("/query"))
    assert {"property": "Labels", "multi_select": {"contains": "studio"}} in query["filter"]["and"]


async def test_waiting_means_a_waiting_status_or_the_waiting_on_tag():
    fake = FakeNotion([
        row("Reply from the printer", stage="Waiting for reply"),
        row("Invoice from Sam", labels=("Waiting on",)),
        row("Write the post"),
    ])
    text = await notion(fake).list_tasks(waiting=True)
    assert "Write the post" not in text and text.count("\n") == 1


async def test_due_within_days_keeps_overdue_and_drops_undated():
    fake = FakeNotion([row("late", when="2026-12-01"), row("soon", when="2026-12-06"),
                       row("far", when="2027-01-30"), row("whenever")])
    text = await notion(fake).list_tasks(due_within_days=3)
    assert [line.split(" (")[0] for line in text.splitlines()] == ["- late", "- soon"]


async def test_at_most_25_lines_and_a_count_of_the_rest():
    fake = FakeNotion([row(f"task {i}") for i in range(30)])
    lines = (await notion(fake).list_tasks()).splitlines()
    assert len(lines) == 26 and lines[-1] == "…and 5 more."


async def test_nothing_open_says_so():
    assert await notion(FakeNotion()).list_tasks() == "No open Notion tasks match."


# --- adding ----------------------------------------------------------------------------


async def test_an_add_is_held_for_approval_with_its_read_back():
    held = []
    model = FakeModel(
        call("add_notion_task", {"title": "Send the quote", "due": "2026-12-12", "tags": ["shop"]}),
        reply("Say Abogi, approve."),
    )
    fake = FakeNotion()
    await run_turn(model, "m", "i", [], await notion(fake).tools(), hold=lambda c, r: held.append(r))
    assert held == ["Add a Notion task: 'Send the quote', due Sat Dec 12, tagged shop."]
    assert not any(path == "/pages" for _, path, _, _ in fake.calls)


async def test_the_add_body_and_never_a_retry():
    fake = FakeNotion()
    reply_text = await notion(fake).add_task("Send the quote", due="2026-12-12", tags=["shop"])
    method, path, body, retry = fake.calls[-1]
    assert (method, path, retry) == ("POST", "/pages", False)
    assert body == {
        "parent": {"type": "data_source_id", "data_source_id": SOURCE},
        "properties": {
            "Task": {"title": [{"text": {"content": "Send the quote"}}]},
            "When": {"date": {"start": "2026-12-12"}},
            "Labels": {"multi_select": [{"name": "shop"}]},
        },
    }
    assert reply_text == "Added the Notion task 'Send the quote'. https://www.notion.so/new"


async def test_waiting_on_uses_a_waiting_status_when_there_is_one():
    body = await notion(FakeNotion()).page_body("Logo files", waiting_on="Sam Example")
    assert body["properties"]["Stage"] == {"status": {"name": "Waiting for reply"}}
    assert body["properties"]["Task"]["title"][0]["text"]["content"] == "Logo files"


async def test_waiting_on_without_such_a_status_tags_it_and_names_the_person():
    body = await notion(FakeNotion(properties=SELECT_PROPERTIES)).page_body("Logo files", waiting_on="Sam Example")
    assert body["properties"]["Tags"] == {"multi_select": [{"name": "Waiting on"}]}
    assert body["properties"]["Name"]["title"][0]["text"]["content"] == "Logo files (waiting on Sam Example)"
    assert "Status" not in body["properties"]


async def test_a_bad_due_date_fails_before_the_owner_is_asked():
    tools = {t.name: t for t in await notion(FakeNotion()).tools()}
    with pytest.raises(ValueError):
        await tools["add_notion_task"].read_back({"title": "x", "due": "next Friday"})


async def test_every_tool_says_what_it_does_and_the_add_says_it_never_edits():
    tools = await notion(FakeNotion()).tools()
    assert [t.name for t in tools] == ["list_tasks", "add_notion_task"]
    assert [t.outward for t in tools] == [False, True]
    assert "never edits or closes" in tools[1].description


# --- limits and errors -----------------------------------------------------------------


def transport(*responses):
    queue = list(responses)
    seen = []

    def handle(request):
        seen.append(request)
        return queue.pop(0)

    return httpx.MockTransport(handle), seen


async def fetch_with(monkeypatch, *responses):
    mock, seen = transport(*responses)
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=mock, **kw))
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    async def token():
        return "test-token"

    return http_fetch(token, sleep=sleep), seen, waits


async def test_a_short_rate_limit_is_waited_out_once(monkeypatch):
    fetch, seen, waits = await fetch_with(
        monkeypatch, httpx.Response(429, headers={"Retry-After": "2"}, json={}), httpx.Response(200, json={"ok": 1})
    )
    assert await fetch("/search", method="POST", body={}) == {"ok": 1}
    assert waits == [2.0] and len(seen) == 2
    assert seen[0].headers["Notion-Version"] == "2026-03-11"


async def test_a_long_rate_limit_says_notion_is_busy(monkeypatch):
    fetch, seen, waits = await fetch_with(monkeypatch, httpx.Response(429, headers={"Retry-After": "30"}, json={}))
    with pytest.raises(NotionError, match=BUSY):
        await fetch("/search", method="POST", body={})
    assert waits == []


async def test_an_add_is_never_retried(monkeypatch):
    fetch, seen, _ = await fetch_with(monkeypatch, httpx.Response(429, headers={"Retry-After": "1"}, json={}))
    with pytest.raises(NotionError, match=BUSY):
        await fetch("/pages", method="POST", body={}, retry=False)
    assert len(seen) == 1


async def test_an_unshared_database_says_how_to_share_it(monkeypatch):
    fetch, _, _ = await fetch_with(monkeypatch, httpx.Response(404, json={"message": "Could not find"}))
    with pytest.raises(NotionError) as error:
        await fetch("/data_sources/x")
    assert str(error.value) == SHARE_HINT


def test_no_token_means_no_connector():
    assert build_notion_connector({}) is None
    assert build_notion_connector({"ABOGI_NOTION_TOKEN": "t"}) is not None
    assert build_notion_connector({"ABOGI_NOTION_TOKEN_VAULT": "https://example.vault.azure.net"}) is not None


# --- the briefing ----------------------------------------------------------------------


async def test_the_briefing_line_names_overdue_and_due_today_and_counts_waiting():
    fake = FakeNotion([
        row("Pay the host", when="2026-12-01"),
        row("Send the quote", when="2026-12-04"),
        row("Call the printer", when="2026-12-04"),
        row("Book the room", when="2026-12-04"),
        row("Logo files", stage="Waiting for reply"),
    ])
    line = await notion(fake).briefing_line(datetime(2026, 12, 4, 7))
    assert line == (
        "Notion: 1 overdue, 3 due today: Pay the host (overdue), Send the quote, Call the printer and 1 more; "
        "1 waiting on others."
    )


async def test_a_quiet_day_says_nothing_is_due():
    assert await notion(FakeNotion()).briefing_line(datetime(2026, 12, 4, 7)) == (
        "Notion: nothing overdue or due today."
    )


class Poster:
    def __init__(self):
        self.posts = []

    async def deliver(self, text):
        self.posts.append(text)
        return "the owner's direct messages"


class FakeLine:
    def __init__(self, fail=False):
        self.fail = fail

    async def briefing_line(self, now):
        if self.fail:
            raise NotionError(SHARE_HINT)
        return "Notion: nothing overdue or due today."


def bot(tmp_path, notion_line, poster):
    async def ask(prompt):
        return "Two meetings today."

    async def check():
        return []

    return Unasked(
        ask=ask, check_alerts=check, poster=poster, history=None,
        outbox=Outbox(tmp_path / "outbox.jsonl"), fired=FiredToday(tmp_path / "fired.json"), notion=notion_line,
    )


async def brief(unasked):
    start = datetime(2026, 12, 4, 7, 0, tzinfo=None)
    for step in range(2):
        await unasked.step(start + timedelta(seconds=30 * step))


async def test_the_notion_line_ends_the_briefing(tmp_path):
    poster = Poster()
    await brief(bot(tmp_path, FakeLine(), poster))
    assert poster.posts == ["Two meetings today.\n\nNotion: nothing overdue or due today."]


async def test_notion_that_cannot_be_read_leaves_the_briefing_as_it_was(tmp_path, caplog):
    poster = Poster()
    await brief(bot(tmp_path, FakeLine(fail=True), poster))
    assert poster.posts == ["Two meetings today."]
    assert "Reading Notion for the briefing failed" in caplog.text


# --- the loop's fake model ---------------------------------------------------------------


class Item(SimpleNamespace):
    def model_dump(self, exclude_none=True):
        return dict(vars(self))


def reply(content):
    return SimpleNamespace(output=[Item(type="message", role="assistant", content=content)], output_text=content)


def call(name, arguments):
    return SimpleNamespace(
        output=[Item(type="function_call", call_id="c1", name=name, arguments=json.dumps(arguments))], output_text=""
    )


class FakeModel:
    def __init__(self, *script):
        self.script = list(script)
        self.responses = self

    async def create(self, **request):
        return self.script.pop(0) if len(self.script) > 1 else self.script[0]
