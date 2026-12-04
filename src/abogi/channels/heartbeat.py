"""The bot's heartbeat: a call to the cloud timer every 5 minutes (see `abogi.watch`).

It runs on the bot's own event loop, so a bot that has stopped or hung stops
the heartbeat too, and the cloud tells the owner.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger("abogi.heartbeat")

EVERY = 300.0  # seconds


class Heartbeat:
    """`step(now)` sends at the first step and every `every` seconds after.

    `send()` makes the call; a failure is logged once until a call succeeds,
    and never stops the bot.
    """

    def __init__(self, send: Callable[[], Awaitable[None]], every: float = EVERY) -> None:
        self._send = send
        self._every = every
        self._last: float | None = None
        self._failing = False

    async def step(self, now: float) -> None:
        if self._last is not None and now - self._last < self._every:
            return
        self._last = now
        try:
            await self._send()
        except Exception as error:  # noqa: BLE001 - the cloud will notice if this goes on
            if not self._failing:
                logger.warning("Heartbeat failed: %s: %s", type(error).__name__, error)
            self._failing = True
            return
        if self._failing:
            logger.info("Heartbeat is getting through again.")
        self._failing = False


def http_sender(url: str) -> Callable[[], Awaitable[None]]:
    """POST to the cloud timer's heartbeat URL (it carries its own key)."""
    import httpx

    async def send() -> None:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(url)
            response.raise_for_status()

    return send
