"""Noticing that the bot on the home machine has stopped ("Where unasked work runs").

The Discord bot does all unasked work, so if it stops, briefings and alerts
stop with it, and it cannot say so itself. It sends a heartbeat every 5
minutes to a small cloud function (`cloud/watch`), which checks every 5
minutes and tells the owner once when the bot has not checked in for 15
minutes, and once when it is back.

This module is the whole decision, as pure functions over a small state
(`{"last": ISO time or None, "down": bool}`). It imports nothing else from
Abogi: the cloud function carries a copy of this file.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

STOPPED_AFTER = timedelta(minutes=15)

State = dict[str, Any]
STOPPED = (
    "Abogi's bot on the home machine has not checked in since {when}. Briefings and "
    "alerts are stopped until it is back."
)
BACK = "Abogi's bot is back: it checked in at {when}."


def fresh() -> State:
    return {"last": None, "down": False}


def beat(state: State, now: datetime, zone: str = "UTC") -> tuple[State, str | None]:
    """The bot checked in. Say it is back if the owner was told it had stopped."""
    message = BACK.format(when=_said(now, zone, now)) if state.get("down") else None
    return {"last": now.isoformat(), "down": False}, message


def check(state: State, now: datetime, zone: str = "UTC") -> tuple[State, str | None]:
    """The timer's check: say once that the bot stopped, after 15 minutes without a heartbeat."""
    last = state.get("last")
    if not last or state.get("down"):
        return dict(state), None
    seen = datetime.fromisoformat(last)
    if now - seen < STOPPED_AFTER:
        return dict(state), None
    return {"last": last, "down": True}, STOPPED.format(when=_said(seen, zone, now))


def _said(moment: datetime, zone: str, now: datetime) -> str:
    """ "3:10 PM", or "Dec 4, 11:50 PM" when not on `now`'s day, in the owner's time zone."""
    place = ZoneInfo(zone or "UTC")
    local = moment.astimezone(place)
    clock = local.strftime("%I:%M %p").lstrip("0")
    same_day = local.date() == now.astimezone(place).date()
    return clock if same_day else f"{local.strftime('%b')} {local.day}, {clock}"
