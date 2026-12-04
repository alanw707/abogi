"""Briefing times, the alert queue, the tray's outbox reader, and speaking first."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from test_voice import Clock, FakeConnection, FakePlayer, audio, created, done, warmed

from abogi.channels.proactive import (
    SAY_AS_WRITTEN,
    AlertQueue,
    Briefings,
    alert_prompt,
    parse_alerts,
    parse_times,
    to_speak,
)
from abogi.channels.voice import IDLE, VoiceSession

LA = ZoneInfo("America/Los_Angeles")


def at(hour, minute, day=23):
    return datetime(2026, 11, day, hour, minute, tzinfo=LA)


def test_times_parse_and_bad_ones_are_ignored():
    assert parse_times("17:45, 07:30, soon") == [time(7, 30), time(17, 45)]
    assert parse_times("") == []


def test_a_briefing_fires_once_a_day_within_its_grace():
    briefings = Briefings([time(7, 30)])
    assert not briefings.due(at(7, 29))
    assert briefings.due(at(7, 31))
    assert not briefings.due(at(7, 45))  # already given today
    assert briefings.due(at(7, 35, day=24))  # and again tomorrow


def test_starting_late_does_not_give_the_morning_briefing():
    assert not Briefings([time(7, 30)]).due(at(12, 0))


def test_each_alert_is_said_once():
    queue = AlertQueue()
    alert = {"id": "event:e1", "text": "Dentist starts at 2:00 PM, in 8 minutes."}
    assert queue.add([alert]) == 1
    assert queue.add([alert]) == 0  # the next check returns it again
    assert queue.pop() == alert["text"]
    assert queue.pop() is None


def test_an_unreadable_answer_is_no_alerts():
    assert parse_alerts("not json") == []
    assert parse_alerts('{"alerts": [{"id": "a", "text": "b"}, 3]}') == [{"id": "a", "text": "b"}]
    assert alert_prompt("Soon.").startswith("(Abogi alert)")


# --- the tray reads the bot's outbox ---------------------------------------------------


def item(n, kind="alert", text=None):
    return {"id": f"i{n}", "at": "2026-12-04T07:00:00", "kind": kind, "text": text or f"alert {n}"}


def test_on_its_first_read_the_tray_counts_everything_already_there_as_seen():
    assert to_speak([item(1), item(2)], None, 0.0) == ([], "i2")
    assert to_speak([], None, 0.0) == ([], "")  # an empty outbox: whatever comes next is new
    assert to_speak([item(1)], "", 0.0) == ([SAY_AS_WRITTEN["alert"] + "alert 1"], "i1")


def test_a_new_alert_is_said_whole_when_the_pc_was_used_lately():
    said, seen = to_speak([item(1), item(2)], "i1", minutes_idle=3)
    assert said == ["(Abogi alert) Say this as written: alert 2"] and seen == "i2"


def test_items_raised_while_the_owner_was_away_are_marked_seen_unsaid():
    assert to_speak([item(1), item(2), item(3)], "i1", minutes_idle=45) == ([], "i3")


def test_a_briefing_is_cut_to_three_lines_and_says_where_the_rest_is():
    briefing = item(2, "briefing", "Three meetings.\n\nFirst at 9 AM.\nSecond at noon.\nThird at 4 PM.")
    said, _ = to_speak([item(1), briefing], "i1", 0.0)
    assert said == [
        "(Abogi briefing) Say this as written: Three meetings. First at 9 AM. Second at noon. The rest is in Discord."
    ]
    short = item(3, "briefing", "Nothing needs you.")
    assert to_speak([short], "", 0.0)[0] == ["(Abogi briefing) Say this as written: Nothing needs you."]


def test_a_trimmed_outbox_does_not_replay_old_items():
    assert to_speak([item(5), item(6)], "i1", 0.0) == ([], "i6")


def session_parts():
    connection, player, clock = FakeConnection(), FakePlayer(), Clock()
    return VoiceSession(connection, player, clock=clock), connection, player, clock


async def test_announce_speaks_first_only_when_idle():
    session, connection, player, clock = session_parts()
    await warmed(session, clock)
    assert await session.announce(alert_prompt("Dentist soon.")) is True
    assert connection.names() == ["item.create", "response.create"]
    assert connection.sent[0][1]["item"].content[0].text.startswith("(Abogi alert)")
    await session.handle(created("a1"))
    await session.handle(audio("a1", b"soon"))
    assert bytes(player.played) == b"soon"
    assert await session.announce("again") is False  # busy speaking: wait
    await session.handle(done("a1"))
    assert session.state == IDLE


async def test_the_owner_can_interrupt_an_announcement():
    session, connection, _, clock = session_parts()
    await warmed(session, clock)
    await session.announce("(Abogi briefing) Give me my briefing.")
    await session.handle(created("b1"))
    await session.key_down()
    assert ("response.cancel", {"response_id": "b1"}) in connection.sent
