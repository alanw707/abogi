"""Noticing that the bot has stopped: the cloud's decision, and the bot's heartbeat."""

import logging
from datetime import UTC, datetime, timedelta

from abogi.channels.discord import build_heartbeat
from abogi.channels.heartbeat import Heartbeat
from abogi.watch import beat, check, fresh

ZONE = "America/Los_Angeles"
T0 = datetime(2026, 12, 4, 23, 10, tzinfo=UTC)  # 3:10 PM in the owner's zone


def minutes(n):
    return T0 + timedelta(minutes=n)


# --- the cloud's decision ---------------------------------------------------------------


def test_nothing_is_said_before_the_first_heartbeat():
    assert check(fresh(), minutes(60), ZONE) == (fresh(), None)


def test_nothing_is_said_while_the_heartbeat_is_under_15_minutes_old():
    state, said = beat(fresh(), T0, ZONE)
    assert said is None
    assert check(state, minutes(14), ZONE)[1] is None


def test_the_owner_is_told_once_after_15_minutes_and_once_when_it_is_back():
    state, _ = beat(fresh(), T0, ZONE)
    state, said = check(state, minutes(15), ZONE)
    assert said == (
        "Abogi's bot on the home machine has not checked in since 3:10 PM. "
        "Briefings and alerts are stopped until it is back."
    )
    state, again = check(state, minutes(20), ZONE)
    assert again is None  # told once
    state, back = beat(state, minutes(40), ZONE)
    assert back == "Abogi's bot is back: it checked in at 3:50 PM."
    assert beat(state, minutes(45), ZONE)[1] is None


def test_a_stop_noticed_the_next_day_says_the_day():
    state, _ = beat(fresh(), T0, ZONE)
    said = check(state, T0 + timedelta(hours=12), ZONE)[1]
    assert "since Dec 4, 3:10 PM" in said


# --- the bot's heartbeat ------------------------------------------------------------------


async def test_the_heartbeat_goes_at_the_start_and_every_5_minutes():
    sent = []

    async def send():
        sent.append(1)

    heart = Heartbeat(send)
    for second in range(0, 901, 30):  # 15 minutes of 30-second steps
        await heart.step(float(second))
    assert len(sent) == 4  # at 0, 5, 10 and 15 minutes


async def test_a_failing_heartbeat_is_logged_once_and_never_raises(caplog):
    calls = {"n": 0}

    async def send():
        calls["n"] += 1
        if calls["n"] < 3:
            raise OSError("no network")

    heart = Heartbeat(send, every=1)
    with caplog.at_level(logging.INFO, logger="abogi.heartbeat"):
        for second in range(4):
            await heart.step(float(second))
    messages = [r.getMessage() for r in caplog.records]
    assert sum("Heartbeat failed" in m for m in messages) == 1
    assert sum("getting through again" in m for m in messages) == 1


def test_without_a_url_there_is_no_heartbeat_and_the_log_says_so(caplog):
    with caplog.at_level(logging.WARNING, logger="abogi.discord"):
        assert build_heartbeat({}) is None
    assert "ABOGI_HEARTBEAT_URL is not set" in caplog.text
    assert build_heartbeat({"ABOGI_HEARTBEAT_URL": "https://example.test/api/heartbeat"}) is not None
