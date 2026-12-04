"""Reading the hub's briefings group: parsing, the decisions, the reader, and the briefing."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from abogi.channels.unasked import HELD_HEADING, FiredToday, Outbox, Unasked
from abogi.skills.hub import (
    SITES_HEADING,
    Feed,
    Hub,
    HubReader,
    brief_line,
    feed_from,
    hub_alerts,
    parse_post,
    site_lines,
    usual_time,
)

ZONE = ZoneInfo("America/Los_Angeles")


def at(hour, minute=0, day=4):
    return datetime(2026, 12, day, hour, minute, tzinfo=ZONE)


def post(site, day, sessions, users=None, *, posted=None, prefix=""):
    """A Discord message as Hermes posts it: the title names the day before it is posted."""
    users = sessions if users is None else users
    posted = posted or datetime.combine(day + timedelta(days=1), time(1, 0), ZONE)
    body = "No traffic recorded.\n" if sessions == 0 else ""
    content = (
        f"{prefix}📊 **GA4 Daily — {site}** ({day:%b} {day.day}, {day.year} PT)\n"
        f"{body}Sessions: {sessions} | Users: {users} | New: {users // 2}"
    )
    return {"id": str(hash((site, day))), "content": content, "timestamp": posted.astimezone(ZoneInfo("UTC")).isoformat()}


def feed(site, sessions_by_day, **kwargs):
    """A feed whose last entry is yesterday (Dec 3), oldest first."""
    last = date(2026, 12, 3)
    days = [last - timedelta(days=n) for n in reversed(range(len(sessions_by_day)))]
    return feed_from(f"ga4-{site.split('.')[0]}", [post(site, d, s, **kwargs) for d, s in zip(days, sessions_by_day, strict=True)])


# --- parsing ---------------------------------------------------------------------------


def test_a_post_gives_its_site_day_and_numbers():
    parsed = parse_post(post("example.com", date(2026, 12, 3), 68, 66, prefix="Cronjob Response: ga4 (job_id 1)\n-----\n"))
    assert (parsed.site, parsed.day, parsed.sessions, parsed.users, parsed.new) == ("example.com", date(2026, 12, 3), 68, 66, 33)


def test_a_day_without_traffic_still_parses():
    assert parse_post(post("quiet.example", date(2026, 12, 3), 0)).sessions == 0


def test_a_post_that_does_not_match_gives_nothing():
    assert parse_post({"content": "Restarted the gateway.", "timestamp": "2026-12-04T09:00:00+00:00"}) is None
    assert parse_post({"content": "📊 **GA4 Daily — example.com** (Dec 3, 2026 PT)\nfigures to follow"}) is None


def test_a_repeated_day_keeps_its_latest_post():
    day = date(2026, 12, 3)
    early = post("example.com", day, 10, posted=at(1))
    late = post("example.com", day, 12, posted=at(2))
    assert [d.sessions for d in feed_from("ga4-example", [late, early]).days] == [12]


# --- usual time and site lines -------------------------------------------------------------


def test_the_usual_time_is_the_middle_of_the_last_posting_times():
    days = [date(2026, 12, n) for n in (1, 2, 3)]
    messages = [post("example.com", d, 5, posted=datetime.combine(d + timedelta(days=1), time(1, m), ZONE)) for d, m in zip(days, (0, 10, 5), strict=True)]
    assert usual_time(feed_from("ga4-example", messages), ZONE) == time(1, 5)
    assert usual_time(feed_from("ga4-example", messages[:2]), ZONE) is None


def test_site_lines_compare_yesterday_with_the_7_day_average():
    hub = Hub([feed("example.com", [60] * 7 + [69]), feed("new.example", [4, 5]), Feed("ga4-gone", [])], [])
    assert site_lines(hub, at(7)) == [
        "example.com: 69 sessions, 69 users (up 15% on the 7-day average).",
        "gone: no figures for yesterday.",
        "new.example: 5 sessions, 5 users.",
    ]


def test_a_feed_whose_post_did_not_come_says_so():
    hub = Hub([feed("example.com", [60, 60, 60])], [])
    assert site_lines(hub, at(7, day=5)) == ["example.com: no figures for yesterday."]


# --- alerts ----------------------------------------------------------------------------


def test_a_drop_below_half_the_average_is_an_alert():
    alerts = hub_alerts(Hub([feed("example.com", [40] * 7 + [12])], [at(5)]), at(9))
    assert [a["id"] for a in alerts] == ["hub-drop:ga4-example:2026-12-03"]
    assert "under half its 7-day average of 40" in alerts[0]["text"]


def test_a_small_site_never_raises_a_drop_alert():
    assert hub_alerts(Hub([feed("tiny.example", [10] * 7 + [1])], [at(5)]), at(9)) == []


def test_a_feed_an_hour_past_its_usual_time_is_late():
    hub = Hub([feed("example.com", [30, 30, 30, 30])], [at(5)])  # each posted at 01:00 the next day
    hub.feeds[0].days.pop()  # Dec 3's post, due at 01:00 on Dec 4, did not come
    assert hub_alerts(hub, at(1, 59)) == []
    late = hub_alerts(hub, at(2, 0))
    assert [a["id"] for a in late] == ["hub-late:ga4-example:2026-12-04"]
    assert "usually comes by 1:00 AM" in late[0]["text"]


def test_a_feed_that_posted_is_not_late():
    assert hub_alerts(Hub([feed("example.com", [30, 30, 30])], [at(5)]), at(9)) == []


def test_an_evening_feed_is_judged_against_yesterday_evening():
    days = [date(2026, 12, n) for n in (1, 2, 3)]  # the store posts at about 20:15 the same day
    evening = feed_from("ga4-shop", [post("shop.example", d, 30, posted=datetime.combine(d, time(20, 15), ZONE)) for d in days])
    hub = Hub([evening], [at(5)])
    assert hub_alerts(hub, at(10)) == []  # Dec 3's 20:15 post is in
    assert [a["id"] for a in hub_alerts(hub, at(21, 16))] == ["hub-late:ga4-shop:2026-12-04"]


def test_hermes_brief_is_late_at_six_with_nothing_since_midnight():
    yesterday = at(5, 1, day=3)
    assert hub_alerts(Hub([], [yesterday]), at(5, 59)) == []
    assert [a["id"] for a in hub_alerts(Hub([], [yesterday]), at(6))] == ["hub-late:brief:2026-12-04"]
    assert hub_alerts(Hub([], [at(5, 1)]), at(6)) == []


def test_the_opening_line_says_when_hermes_brief_came():
    assert brief_line(Hub([], [at(5, 2), at(5, 1)]), at(7)) == "Hermes's brief came in at 5:01 AM."
    assert brief_line(Hub([], [at(5, 1, day=3)]), at(7)) == "Hermes's brief has not come in."


# --- the reader --------------------------------------------------------------------------


async def test_the_reader_finds_the_feeds_and_the_brief_in_the_group():
    channels = [
        {"id": "c1", "type": 4, "name": "Briefings"},
        {"id": "c2", "type": 4, "name": "Elsewhere"},
        {"id": "f1", "type": 0, "name": "ga4-example", "parent_id": "c1"},
        {"id": "f2", "type": 0, "name": "ga4-stray", "parent_id": "c2"},
        {"id": "b1", "type": 0, "name": "morning-briefs", "parent_id": "c1"},
        {"id": "h1", "type": 0, "name": "health-checks", "parent_id": "c1"},
    ]
    messages = {
        "f1": [post("example.com", date(2026, 12, 3), 68), {"content": "chatter", "timestamp": "2026-12-04T10:00:00+00:00"}],
        "b1": [{"content": "Good morning.", "timestamp": "2026-12-04T13:01:00+00:00"}],
    }
    asked = []

    async def fetch(path, params, **_):
        asked.append((path, params))
        if path == "/channels/own":
            return {"id": "own", "guild_id": "g1"}
        if path == "/guilds/g1/channels":
            return channels
        return messages[path.split("/")[2]]

    hub = await HubReader(fetch, "own").snapshot()
    assert [(f.channel, f.site, [d.sessions for d in f.days]) for f in hub.feeds] == [("ga4-example", "example.com", [68])]
    assert brief_line(hub, at(7)) == "Hermes's brief came in at 5:01 AM."
    assert ("/channels/f1/messages", {"limit": 10}) in asked
    assert not any("f2" in path or "h1" in path for path, _ in asked)


# --- through the bot's unasked work ----------------------------------------------------------


class FakeHub:
    def __init__(self, alerts=(), fail=False):
        self.raised = list(alerts)
        self.fail = fail

    async def briefing(self, now):
        if self.fail:
            raise RuntimeError("Discord said 500")
        return "Hermes's brief came in at 5:01 AM.", f"{SITES_HEADING}\n- example.com: 68 sessions, 66 users."

    async def alerts(self, now):
        if self.fail:
            raise RuntimeError("Discord said 500")
        return list(self.raised)


class Poster:
    def __init__(self):
        self.posts = []

    async def deliver(self, text):
        self.posts.append(text)
        return "the owner's direct messages"


def bot(tmp_path, hub, poster):
    async def ask(prompt):
        return "Two meetings today."

    async def check():
        return []

    return Unasked(
        ask=ask,
        check_alerts=check,
        poster=poster,
        history=None,
        outbox=Outbox(tmp_path / "outbox.jsonl"),
        fired=FiredToday(tmp_path / "fired.json"),
        hub=hub,
    )


async def run(unasked, start, minutes):
    now = start
    while now < start + timedelta(minutes=minutes):
        await unasked.step(now)
        now += timedelta(seconds=30)


async def test_the_briefing_opens_with_hermes_and_ends_with_the_sites(tmp_path):
    poster = Poster()
    await run(bot(tmp_path, FakeHub(), poster), at(7), 1)
    assert poster.posts == [
        "Hermes's brief came in at 5:01 AM.\n\nTwo meetings today.\n\n"
        f"{SITES_HEADING}\n- example.com: 68 sessions, 66 users."
    ]


async def test_a_hub_that_cannot_be_read_leaves_the_briefing_as_it_was(tmp_path, caplog):
    poster = Poster()
    await run(bot(tmp_path, FakeHub(fail=True), poster), at(7), 1)
    assert poster.posts == ["Two meetings today."]
    assert "Reading the hub for the briefing failed" in caplog.text


async def test_hub_alerts_are_said_once(tmp_path):
    poster = Poster()
    hub = FakeHub([{"id": "hub-drop:ga4-example:2026-12-03", "text": "example.com had 12 sessions."}])
    await run(bot(tmp_path, hub, poster), at(10), 20)
    assert poster.posts == ["Alert: example.com had 12 sessions."]


async def test_a_late_alert_at_night_waits_for_the_briefing(tmp_path):
    poster = Poster()
    hub = FakeHub([{"id": "hub-late:ga4-example:2026-12-04", "text": "The example.com analytics post has not come in."}])
    unasked = bot(tmp_path, hub, poster)
    await run(unasked, at(2), 10)
    assert poster.posts == []
    await run(unasked, at(7), 1)
    assert poster.posts[0].endswith(
        f"{SITES_HEADING}\n- example.com: 68 sessions, 66 users.\n\n"
        f"{HELD_HEADING}\n- The example.com analytics post has not come in."
    )
