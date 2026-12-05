"""The pinned board (slice 9): one message, edited in place, only while the channel is private."""

import json
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

from abogi.channels.board import HELD, Board, Parts, alerts_on, errand_lines, held_lines, render
from abogi.connectors.discord import Privacy
from abogi.core.approvals import Approvals
from abogi.core.loop import ToolCall
from abogi.errands import CLEARED, WAITING, WORKING, Errand, ErrandList

NOW = datetime(2026, 12, 5, 9, 5, tzinfo=UTC)


class FakeDiscord:
    def __init__(self, fail_patch: bool = False) -> None:
        self.calls: list[tuple[str, str, dict | None]] = []
        self.fail_patch = fail_patch
        self.made = 0

    async def __call__(self, path, params, *, method="GET", body=None):
        self.calls.append((method, path, body))
        if method == "PATCH" and self.fail_patch:
            raise RuntimeError("404 Unknown Message")
        if method == "POST":
            self.made += 1
            return {"id": f"m{self.made}"}
        return {}


class Poster:
    def __init__(self, private: bool = True) -> None:
        self.private = private

    async def privacy(self):
        return Privacy(self.private, "" if self.private else "everyone can see it")


class Store:
    def __init__(self, values=None) -> None:
        self.values = dict(values or {})

    def get(self, name):
        return self.values.get(name)

    def set(self, name, value):
        self.values[name] = value


class Errands:
    def __init__(self, errands) -> None:
        self.errands = errands

    async def book(self):
        return ErrandList(self.errands)


class Notion:
    async def open_tasks(self, tag=""):
        return [
            SimpleNamespace(title="Renew the domain", due=date(2026, 12, 3)),
            SimpleNamespace(title="Send the invoice", due=date(2026, 12, 5)),
            SimpleNamespace(title="Plan the trip", due=date(2026, 12, 20)),
            SimpleNamespace(title="Someday", due=None),
        ]


def errand(state, **extra):
    return Errand(id="e1", project="the shop", job="add a price test", folder="shop", state=state, **extra)


def test_render_lists_each_section_in_order_with_empty_words():
    text, cut = render(Parts(waiting=["Approve? Send the note"], tasks=["Pay rent"]), NOW)
    assert not cut
    assert text.index("Waiting on you") < text.index("Errands") < text.index("Alerts today") < text.index("Notion")
    assert "- Approve? Send the note" in text and "- Pay rent" in text
    assert "**Errands**\nNone." in text


def test_render_cuts_sections_to_fit_one_message_and_says_so():
    many = [f"alert number {n} " + "x" * 80 for n in range(40)]
    text, cut = render(Parts(alerts=many), NOW)
    assert cut and len(text) <= 2000
    assert "more." in text


def test_held_lines_keep_only_steps_still_waiting():
    raw = json.dumps({"held": [
        {"read_back": "Send the note to the plumber", "expires": (NOW + timedelta(minutes=5)).isoformat()},
        {"read_back": "Old step", "expires": (NOW - timedelta(minutes=1)).isoformat()},
        {"broken": True},
    ]})
    lines = held_lines(raw, NOW)
    assert len(lines) == 1 and "Send the note to the plumber" in lines[0]
    assert held_lines("not json", NOW) == [] and held_lines(None, NOW) == []


def test_errand_lines_link_threads_and_put_questions_first():
    waiting, lines = errand_lines([
        errand(WAITING, thread="123", note="Which currency?"),
        errand(WORKING),
        errand(CLEARED),
    ])
    assert waiting == ["the shop errand asks: Which currency? <#123>"]
    assert len(lines) == 2 and "(waiting on you) <#123>" in lines[0] and "(working)" in lines[1]


def test_alerts_on_takes_today_alerts_only():
    outbox = [
        {"kind": "alert", "at": "2026-12-04T23:00:00", "text": "yesterday"},
        {"kind": "briefing", "at": "2026-12-05T07:00:00", "text": "briefing"},
        {"kind": "alert", "at": "2026-12-05T08:00:00", "text": "today"},
    ]
    assert alerts_on(outbox, NOW) == ["today"]


def test_approvals_listing_gives_time_left():
    clock = [100.0]
    approvals = Approvals(clock=lambda: clock[0], ttl=600)
    approvals.hold("c", ToolCall("1", "send", "{}"), "Send it")
    clock[0] = 160.0
    assert approvals.listing() == [("Send it", 540.0)]


async def test_board_posts_once_pins_then_edits_only_on_change(tmp_path):
    fetch = FakeDiscord()
    held = json.dumps({"held": [{"read_back": "Send it", "expires": (NOW + timedelta(hours=1)).isoformat()}]})
    store = Store({HELD: held})
    board = Board(fetch, "42", Poster(), tmp_path / "board.json", store=store,
                  errands=Errands([errand(WORKING)]), notion=Notion())
    await board.step(NOW)
    methods = [(m, p) for m, p, _ in fetch.calls]
    assert methods == [("POST", "/channels/42/messages"), ("PUT", "/channels/42/pins/m1")]
    posted = fetch.calls[0][2]["content"]
    assert "Approve? Send it" in posted and "the shop: add a price test (working)" in posted
    assert "Renew the domain (overdue)" in posted and "Send the invoice" in posted and "Plan the trip" not in posted
    assert fetch.calls[0][2]["allowed_mentions"] == {"parse": []}

    await board.step(NOW + timedelta(seconds=30))  # within the minute: nothing
    await board.step(NOW + timedelta(minutes=2))  # nothing changed but the time: nothing
    assert len(fetch.calls) == 2

    store.values[HELD] = json.dumps({"held": []})
    await board.step(NOW + timedelta(minutes=4))
    assert fetch.calls[-1][:2] == ("PATCH", "/channels/42/messages/m1")
    assert "**Waiting on you**\nNothing." in fetch.calls[-1][2]["content"]


async def test_board_reposts_when_its_message_is_gone(tmp_path):
    (tmp_path / "board.json").write_text(json.dumps({"message": "old", "text": "x"}))
    fetch = FakeDiscord(fail_patch=True)
    await Board(fetch, "42", Poster(), tmp_path / "board.json").step(NOW)
    assert [m for m, _, _ in fetch.calls] == ["PATCH", "POST", "PUT"]
    assert json.loads((tmp_path / "board.json").read_text())["message"] == "m1"


async def test_board_waits_while_the_channel_is_not_private(tmp_path):
    fetch = FakeDiscord()
    await Board(fetch, "42", Poster(private=False), tmp_path / "board.json").step(NOW)
    assert fetch.calls == []


async def test_hosted_agent_writes_held_steps_for_the_board():
    import asyncio

    from abogi.hosting import app

    approvals = Approvals()
    approvals.hold("c", ToolCall("1", "send", "{}"), "Send it")
    store = Store()
    app.publish_held(approvals, SimpleNamespace(_store=store))
    await asyncio.gather(*app._writes)
    held = json.loads(store.values[HELD])["held"]
    assert [h["read_back"] for h in held] == ["Send it"]
    app.publish_held(approvals, None)  # no memory: nothing to write
