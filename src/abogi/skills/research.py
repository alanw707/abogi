"""Research to a cited report (step 5).

`research` is a tool the main loop can call. It runs its own model call with
the platform's web search, at low reasoning effort (about 12 s with one or two
searches; higher effort hit the deployment's token rate limit), and asks for
a Markdown report with sources. The owner hears a short summary; the full
report is posted in Abogi's own Discord channel, in Discord-sized pieces,
without approval while only the owner can read it (ADR 0005), and recorded
in the History as "ran alone". While the channel is not private it goes to
the owner's direct messages instead. No email draft is made; Abogi drafts an
email of a report only when asked.

Quick factual questions do not need this: the main loop also has web search
directly (see `hosted_tools()`).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from abogi.connectors.discord import CHANNEL
from abogi.core.loop import Tool

logger = logging.getLogger(__name__)

WEB_SEARCH = {"type": "web_search"}

REPORT_INSTRUCTIONS = """\
Research the owner's question with web search. Write a report in Markdown:
- First line: a two-sentence summary that answers the question, with no links \
(it is read aloud).
- Then "## Findings": the key points, each with its source as a Markdown link.
- Then "## Sources": every page you used.
Prefer primary and recent sources; say when sources disagree or are old.
"""


def hosted_tools(env: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    """Platform tools for the main loop: web search, unless ABOGI_WEB_SEARCH=off."""
    env = os.environ if env is None else env
    return [] if (env.get("ABOGI_WEB_SEARCH") or "").lower() == "off" else [WEB_SEARCH]


def summary_of(report: str) -> str:
    """The report's opening lines, up to the first heading: what is read aloud."""
    lines = []
    for line in report.strip().splitlines():
        if line.startswith("#"):
            if lines:
                break
            continue
        if line.strip():
            lines.append(line.strip())
    return " ".join(lines)


class ResearchSkill:
    def __init__(self, client: Any, model: str, poster: Any = None, history: Any = None) -> None:
        self._client = client
        self._model = model
        self._poster = poster  # a PrivatePoster (Abogi's channel or the owner's DMs), or None
        self._history = history  # records a post in Abogi's channel as "ran alone", or None

    def tool(self) -> Tool:
        return Tool(
            "research",
            "Research a question on the web and write a cited report. Use for questions "
            "that need several sources or a comparison; quick facts do not need it. "
            "Takes about 15 seconds. The full report is posted in Abogi's own Discord channel "
            "(or the owner's Discord direct messages while that channel is not private).",
            {
                "type": "object",
                "properties": {"question": {"type": "string", "description": "The question, in full."}},
                "required": ["question"],
            },
            self._run,
        )

    async def _run(self, arguments: dict[str, Any]) -> str:
        question = str(arguments["question"])
        response = await self._client.responses.create(
            model=self._model,
            instructions=REPORT_INSTRUCTIONS,
            input=question,
            tools=[WEB_SEARCH],
            reasoning={"effort": "low"},
        )
        report = response.output_text or ""
        if not report:
            return "The research found nothing usable."
        summary = summary_of(report)
        where = await self._post(question, report)
        return f"Summary: {summary}\n{where}"

    async def _post(self, question: str, report: str) -> str:
        """Post the report where only the owner can read it (ADR 0005)."""
        if self._poster is None or not getattr(self._poster, "configured", False):
            return "The full report could not be posted: Abogi's Discord channel is not configured."
        try:
            where = await self._poster.deliver(f"**Research: {question}**\n\n{report}")
        except Exception as error:  # noqa: BLE001 - the summary is still worth saying
            logger.warning("Posting the research report failed: %s: %s", type(error).__name__, error)
            return f"The full report could not be posted ({type(error).__name__}: {error})."
        if where == CHANNEL and self._history is not None:
            zone = (os.environ.get("ABOGI_TIMEZONE") or "").strip()
            when = datetime.now(ZoneInfo(zone)) if zone else datetime.now().astimezone()
            await self._history.record(f'Post the research report on "{question[:80]}" in Abogi\'s channel.',
                                       "Posted.", when, ran_alone=True)
        return f"The full report, with sources, is posted in {where}."
