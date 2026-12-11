"""The bot's unasked work, driven through `Unasked.step` with a fake clock and fakes at the edges."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from abogi.channels.proactive import BRIEFING_PROMPT
from abogi.channels.unasked import HELD_HEADING, FiredToday, Outbox, Unasked, read_outbox
from abogi.connectors.discord import CHANNEL, DIRECT

ZONE = ZoneInfo("America/Los_Angeles")


def at(hour, minute=0, day=4):
    return datetime(2026, 12, day, hour, minute, tzinfo=ZONE)


class Poster:
    def __init__(self, where=CHANNEL):
        self.where = where
        self.posts = []

    async def deliver(self, text):
        self.posts.append((self.where, text))
        return self.where


class History:
    def __init__(self):
        self.entries = []

    async def record(self, read_back, outcome, when, *, ran_alone=False):
        self.entries.append((read_back, ran_alone))


class World:
    """One bot's edges: the agent, the alert check, Discord, the History and files."""

    def __init__(self, tmp_path, *, times="", where=CHANNEL, briefing="Two meetings today."):
        self.tmp_path = tmp_path
        self.times = times
        self.poster = Poster(where)
        self.history = History()
        self.asked = []
        self.alerts = []
        self.briefing = briefing
        self.bot = self.start()

    def start(self):
        """A bot (re)started over the same files."""

        async def ask(prompt):
            self.asked.append(prompt)
            return self.briefing

        async def check():
            return list(self.alerts)

        return Unasked(
            ask=ask,
            check_alerts=check,
            poster=self.poster,
            history=self.history,
            outbox=Outbox(self.tmp_path / "outbox.jsonl"),
            fired=FiredToday(self.tmp_path / "fired.json"),
            times=self.times,
            alert_every=300,
        )

    def posts(self):
        return [text for _, text in self.poster.posts]


async def run(bot, start, minutes, every=timedelta(seconds=30)):
    now = start
    while now < start + timedelta(minutes=minutes):
        await bot.step(now)
        now += every


# --- alerts ------------------------------------------------------------------------


async def test_an_alert_is_posted_once_and_recorded_as_ran_alone(tmp_path):
    world = World(tmp_path)
    world.alerts = [{"id": "event:e1", "text": "A meeting starts in 8 minutes."}]
    await run(world.bot, at(10), 20)
    assert world.posts() == ["Alert: A meeting starts in 8 minutes."]
    assert world.history.entries == [("Post the alert in Abogi's channel.", True)]


async def test_alerts_are_checked_every_few_minutes_not_every_step(tmp_path):
    world = World(tmp_path)
    calls = []

    async def check():
        calls.append(1)
        return []

    world.bot._check_alerts = check
    await run(world.bot, at(10), 15)
    assert len(calls) == 3  # at 0, 5 and 10 minutes


async def test_when_the_channel_is_not_private_the_alert_goes_to_the_owners_dms_unrecorded(tmp_path):
    world = World(tmp_path, where=DIRECT)
    world.alerts = [{"id": "x", "text": "CI failed."}]
    await world.bot.step(at(10))
    assert world.poster.posts == [(DIRECT, "Alert: CI failed.")]
    assert world.history.entries == []  # only posts in Abogi's channel ran alone


# --- briefings ---------------------------------------------------------------------


async def test_a_briefing_comes_at_7_without_any_setting(tmp_path):
    world = World(tmp_path)
    await run(world.bot, at(6, 50), 20)
    assert world.asked == [BRIEFING_PROMPT]
    assert world.posts() == ["Two meetings today."]
    assert ("Post the briefing in Abogi's channel.", True) in world.history.entries


async def test_set_times_replace_the_default(tmp_path):
    world = World(tmp_path, times="08:15, 18:00")
    await run(world.bot, at(6, 55), 90)
    assert world.asked == [BRIEFING_PROMPT]  # 08:15 only, not 07:00
    await run(world.bot, at(17, 59), 5)
    assert len(world.asked) == 2


async def test_briefings_set_off_never_come(tmp_path):
    world = World(tmp_path, times="off")
    await run(world.bot, at(6, 50), 20)
    assert world.asked == [] and world.posts() == []


async def test_a_restart_does_not_repeat_todays_briefing(tmp_path):
    world = World(tmp_path)
    await run(world.bot, at(7), 2)
    world.bot = world.start()  # the bot restarts at 07:05
    await run(world.bot, at(7, 5), 10)
    assert len(world.asked) == 1
    world.bot = world.start()
    await run(world.bot, at(7, day=5), 2)  # but tomorrow's comes
    assert len(world.asked) == 2


async def test_a_briefing_more_than_30_minutes_late_is_skipped(tmp_path):
    world = World(tmp_path)
    await run(world.bot, at(12), 10)  # the bot starts at noon
    assert world.asked == []


async def test_a_long_briefing_is_handed_to_the_poster_whole(tmp_path):
    world = World(tmp_path, briefing="line\n" * 1000)
    await world.bot.step(at(7))
    assert len(world.posts()) == 1  # the poster splits it into Discord-sized pieces


# --- quiet hours --------------------------------------------------------------------


async def test_an_alert_at_night_is_held_and_listed_after_the_next_briefing(tmp_path):
    world = World(tmp_path)
    world.alerts = [{"id": "ci", "text": "CI failed on main."}]
    await world.bot.step(at(23))
    assert world.posts() == []
    world.alerts = []  # no longer current by morning: still listed
    await run(world.bot, at(7, day=5), 1)
    assert world.posts() == [f"Two meetings today.\n\n{HELD_HEADING}\n- CI failed on main."]
    await run(world.bot, at(18, day=5), 1)  # the list was emptied
    assert len(world.posts()) == 1


async def test_an_alert_just_before_10_pm_is_posted_at_once(tmp_path):
    world = World(tmp_path)
    world.alerts = [{"id": "m", "text": "A meeting starts in 5 minutes."}]
    await world.bot.step(at(21, 59))
    assert world.posts() == ["Alert: A meeting starts in 5 minutes."]


async def test_a_briefing_with_nothing_held_has_no_heading(tmp_path):
    world = World(tmp_path)
    await world.bot.step(at(7))
    assert HELD_HEADING not in world.posts()[0]


# --- the outbox ---------------------------------------------------------------------


async def test_every_briefing_and_alert_goes_to_the_outbox_wherever_it_was_posted(tmp_path):
    world = World(tmp_path, where=DIRECT)
    world.alerts = [{"id": "a", "text": "CI failed."}]
    await world.bot.step(at(7))
    items = read_outbox(tmp_path / "outbox.jsonl")
    assert [(i["kind"], i["text"]) for i in items] == [("briefing", "Two meetings today."), ("alert", "CI failed.")]
    assert all(i["id"] and i["at"].startswith("2026-12-04T07:00") for i in items)


def test_the_outbox_keeps_only_the_newest_items(tmp_path):
    outbox = Outbox(tmp_path / "outbox.jsonl", keep=3)
    for n in range(5):
        outbox.append("alert", f"alert {n}", at(10))
    assert [i["text"] for i in outbox.read()] == ["alert 2", "alert 3", "alert 4"]
    assert not list(tmp_path.glob(".outbox*"))  # no temporary file left behind
