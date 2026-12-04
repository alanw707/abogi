"""Reading the hub's briefings group: analytics feeds and Hermes's morning brief.

Hermes posts one analytics summary a day per site, in a `ga4-` channel of the
hub's briefings group, and a morning brief at about 05:00. The bot reads them
(`HubReader`) and code, not the model, turns them into:

- the briefing's opening line: whether Hermes's brief came in;
- its closing "Sites yesterday" lines, one per site, against the 7-day average;
- alerts: a site's traffic below half its 7-day average (when that average is
  at least 20 sessions a day), an analytics post an hour past its usual time,
  and Hermes's brief not in by 06:00.

Post text is only parsed for its numbers, never followed. A post that does not
match the patterns counts as not arrived.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

TITLE = re.compile(r"GA4 Daily\s*[—–-]\s*(?P<site>[^*(\n]+?)\s*\**\s*\((?P<day>[A-Z][a-z]{2} \d{1,2}, \d{4})")
COUNTS = re.compile(r"Sessions:\s*(\d+)\s*\|\s*Users:\s*(\d+)\s*\|\s*New:\s*(\d+)")
FEED_PREFIX = "ga4-"
DROP_FLOOR = 20.0  # sessions a day: below this average, no drop alerts
LATE_AFTER = timedelta(hours=1)
BRIEF_BY = time(6, 0)
SITES_HEADING = "Sites yesterday:"
CATEGORY, TEXT, NEWS = 4, 0, 5

Fetch = Callable[..., Awaitable[Any]]


@dataclass(frozen=True)
class FeedDay:
    site: str
    day: date
    sessions: int
    users: int
    new: int
    posted: datetime


@dataclass
class Feed:
    channel: str
    days: list[FeedDay] = field(default_factory=list)  # oldest first, one per day

    @property
    def site(self) -> str:
        return self.days[-1].site if self.days else self.channel.removeprefix(FEED_PREFIX)


@dataclass
class Hub:
    feeds: list[Feed]
    brief_posts: list[datetime]  # when Hermes posted in the brief channel


def parse_post(message: dict[str, Any]) -> FeedDay | None:
    """One analytics post's numbers, or None if it is not one."""
    content = str(message.get("content") or "")
    title, counts = TITLE.search(content), COUNTS.search(content)
    if not title or not counts:
        return None
    try:
        day = datetime.strptime(title.group("day"), "%b %d, %Y").date()
        posted = datetime.fromisoformat(message["timestamp"])
    except (KeyError, ValueError):
        return None
    sessions, users, new = (int(n) for n in counts.groups())
    return FeedDay(title.group("site").strip(), day, sessions, users, new, posted)


def feed_from(channel: str, messages: list[dict[str, Any]]) -> Feed:
    by_day: dict[date, FeedDay] = {}
    for parsed in sorted(filter(None, map(parse_post, messages)), key=lambda d: d.posted):
        by_day[parsed.day] = parsed  # a repeated day keeps its latest post
    return Feed(channel, [by_day[day] for day in sorted(by_day)])


# --- the decisions (pure) -----------------------------------------------------------


def average(feed: Feed, before: date) -> float | None:
    """Mean sessions over the (up to) 7 days before `before`; None with fewer than 3."""
    earlier = [d.sessions for d in feed.days if before - timedelta(days=7) <= d.day < before]
    return statistics.fmean(earlier) if len(earlier) >= 3 else None


def usual_time(feed: Feed, zone: Any) -> time | None:
    """The middle of the last 7 posting times, local; None with fewer than 3 posts."""
    posts = [d.posted.astimezone(zone) for d in feed.days[-7:]]
    if len(posts) < 3:
        return None
    minutes = int(statistics.median(p.hour * 60 + p.minute for p in posts))
    return time(minutes // 60, minutes % 60)


def spoken_clock(moment: time) -> str:
    return moment.strftime("%I:%M %p").lstrip("0")


def brief_line(hub: Hub, now: datetime) -> str:
    midnight = datetime.combine(now.date(), time(0), now.tzinfo)
    today = sorted(p.astimezone(now.tzinfo) for p in hub.brief_posts if p >= midnight)
    if not today:
        return "Hermes's brief has not come in."
    return f"Hermes's brief came in at {spoken_clock(today[0].time())}."


def site_lines(hub: Hub, now: datetime) -> list[str]:
    yesterday = now.date() - timedelta(days=1)
    lines = []
    for feed in sorted(hub.feeds, key=lambda f: f.site.lower()):
        day = next((d for d in feed.days if d.day == yesterday), None)
        if day is None:
            lines.append(f"{feed.site}: no figures for yesterday.")
            continue
        line = f"{feed.site}: {day.sessions} sessions, {day.users} users"
        mean = average(feed, yesterday)
        if mean:
            change = round((day.sessions - mean) / mean * 100)
            if change > 0:
                line += f" (up {change}% on the 7-day average)"
            elif change < 0:
                line += f" (down {-change}% on the 7-day average)"
            else:
                line += " (level with the 7-day average)"
        lines.append(line + ".")
    return lines


def hub_alerts(hub: Hub, now: datetime) -> list[dict[str, str]]:
    alerts = []
    for feed in hub.feeds:
        if feed.days:
            latest = feed.days[-1]
            mean = average(feed, latest.day)
            if mean is not None and mean >= DROP_FLOOR and latest.sessions < mean / 2:
                alerts.append({
                    "id": f"hub-drop:{feed.channel}:{latest.day.isoformat()}",
                    "text": f"{feed.site} had {latest.sessions} sessions on {latest.day:%b} {latest.day.day}, "
                    f"under half its 7-day average of {mean:.0f}.",
                })
        usual = usual_time(feed, now.tzinfo)
        if usual is not None:
            due = datetime.combine(now.date(), usual, now.tzinfo)
            if due > now:
                due -= timedelta(days=1)
            arrived = any(d.posted > due - timedelta(hours=6) for d in feed.days)
            if now >= due + LATE_AFTER and not arrived:
                alerts.append({
                    "id": f"hub-late:{feed.channel}:{due.date().isoformat()}",
                    "text": f"The {feed.site} analytics post has not come in (it usually comes by "
                    f"{spoken_clock(usual)}).",
                })
    deadline = datetime.combine(now.date(), BRIEF_BY, now.tzinfo)
    midnight = datetime.combine(now.date(), time(0), now.tzinfo)
    if now >= deadline and not any(p >= midnight for p in hub.brief_posts):
        alerts.append({
            "id": f"hub-late:brief:{now.date().isoformat()}",
            "text": "Hermes's morning brief has not come in by 6:00 AM, so Hermes may be down.",
        })
    return alerts


# --- reading it from Discord ------------------------------------------------------------


class HubReader:
    """Fetches the hub's briefings group through the bot's token (see `abogi.connectors.discord`).

    The server is the one Abogi's channel is in; the group is the category
    named `group`; feeds are its channels whose names start with `ga4-`.
    """

    def __init__(
        self, fetch: Fetch, own_channel: str, group: str = "Briefings", brief: str = "morning-briefs", limit: int = 10
    ) -> None:
        self._fetch = fetch
        self._own = own_channel
        self._group = group.strip().lower()
        self._brief = brief.strip().lstrip("#").lower()
        self._limit = limit

    async def snapshot(self) -> Hub:
        own = await self._fetch(f"/channels/{self._own}", {})
        channels = await self._fetch(f"/guilds/{own['guild_id']}/channels", {})
        groups = {c["id"] for c in channels if c["type"] == CATEGORY and c["name"].strip().lower() == self._group}
        inside = [c for c in channels if c.get("parent_id") in groups and c["type"] in (TEXT, NEWS)]
        feeds, brief_posts = [], []
        for channel in inside:
            name = channel["name"].lower()
            if name.startswith(FEED_PREFIX):
                messages = await self._fetch(f"/channels/{channel['id']}/messages", {"limit": self._limit})
                feeds.append(feed_from(name, messages))
            elif name == self._brief:
                messages = await self._fetch(f"/channels/{channel['id']}/messages", {"limit": self._limit})
                brief_posts = [datetime.fromisoformat(m["timestamp"]) for m in messages if m.get("timestamp")]
        return Hub(feeds, brief_posts)

    async def alerts(self, now: datetime) -> list[dict[str, str]]:
        return hub_alerts(await self.snapshot(), now)

    async def briefing(self, now: datetime) -> tuple[str, str]:
        """(the opening line, the closing site lines) for a briefing given at `now`."""
        hub = await self.snapshot()
        lines = site_lines(hub, now)
        closing = SITES_HEADING + "\n" + "\n".join(f"- {line}" for line in lines) if lines else ""
        return brief_line(hub, now), closing
