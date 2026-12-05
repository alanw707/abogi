"""Notion: the owner's tasks, read and added (slice 5).

Abogi reads the task database the owner shared with its connection and may
add a task after the owner's approval (ADR 0004). It never edits or closes a
task. The database is found by search (the connection sees only what the
owner shared) or set with `ABOGI_NOTION_TASKS` (a database URL or id). Its
fields are read by type, so the owner's column names do not matter: the
title, the first status property (else a select named "Status"), the first
multi-select (tags) and the first date (due).

The token is an internal connection token with Read content and Insert
content. Locally it comes from `ABOGI_NOTION_TOKEN`; the hosted agent reads it
from Key Vault when `ABOGI_NOTION_TOKEN_VAULT` names one (secret
`ABOGI_NOTION_TOKEN_SECRET`, default "notion-token"). With neither set there
is no Notion connector.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

import httpx

from abogi.core.loop import Tool

API = "https://api.notion.com/v1"
VERSION = "2026-03-11"
MAX_LINES = 25
MAX_ROWS = 500
RETRY_WAIT = 5.0  # seconds: a longer Retry-After is not waited for
WAITING_TAG = "Waiting on"
BRIEF_NAMES = 3
SHARE_HINT = (
    "Notion says the task database is not shared with Abogi's connection. In Notion, open the "
    "database, then ••• > Connections > Add connections, and pick Abogi's connection."
)
BUSY = "Notion is busy, try again in a minute."

# fetch(path, *, method="GET", body=None, retry=True) -> JSON dict
Fetch = Callable[..., Awaitable[Any]]


class NotionError(RuntimeError):
    """A failure worded for the owner."""


def http_fetch(
    token: Callable[[], Awaitable[str]],
    timeout: float = 20.0,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> Fetch:
    async def fetch(path: str, *, method: str = "GET", body: Any = None, retry: bool = True) -> Any:
        headers = {"Authorization": f"Bearer {await token()}", "Notion-Version": VERSION}
        for attempt in (1, 2):
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.request(method, f"{API}{path}", headers=headers, json=body)
            wait = _retry_after(response)
            if response.status_code == 429 and retry and attempt == 1 and wait is not None and wait <= RETRY_WAIT:
                await sleep(wait)
                continue
            check(response.status_code, _message(response))
            return response.json() if response.content else {}
        raise NotionError(BUSY)  # pragma: no cover - the loop always returns or raises

    return fetch


def check(status: int, message: str) -> None:
    """Raise the owner's wording for a failed Notion call."""
    if status < 400:
        return
    if status == 429:
        raise NotionError(BUSY)
    if status in (403, 404):
        raise NotionError(SHARE_HINT)
    raise NotionError(f"Notion said {status}: {message}")


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers.get("Retry-After", ""))
    except ValueError:
        return None


def _message(response: httpx.Response) -> str:
    try:
        return str(response.json().get("message", ""))
    except ValueError:
        return response.text[:200]


# --- the database's shape ----------------------------------------------------


@dataclass(frozen=True)
class Schema:
    title: str
    status: str = ""  # property name; "" when the database has none
    status_kind: str = ""  # "status" or "select"
    done: frozenset[str] = frozenset()  # status values that mean done
    waiting: str = ""  # a status value containing "waiting", if any
    tags: str = ""
    tag_names: frozenset[str] = frozenset()
    due: str = ""
    in_progress: frozenset[str] = frozenset()  # status values that mean in progress


def schema_from(properties: Mapping[str, Any]) -> Schema:
    """Pick the task fields by type (spec decision 3)."""
    def first(kind: str) -> str:
        return next((name for name, prop in properties.items() if prop.get("type") == kind), "")

    title = first("title")
    if not title:
        raise NotionError("The task database has no title property.")
    status, kind, done, options = first("status"), "", frozenset[str](), []
    if status:
        kind = "status"
        spec = properties[status].get("status", {})
        options = spec.get("options", [])
        ids = {o.get("id"): o.get("name", "") for o in options}
        done = frozenset(
            ids.get(option_id, "")
            for group in spec.get("groups", [])
            if str(group.get("name", "")).lower() == "complete"
            for option_id in group.get("option_ids", [])
        )
    else:
        status = next(
            (n for n, p in properties.items() if p.get("type") == "select" and n.strip().lower() == "status"), ""
        )
        if status:
            kind = "select"
            options = properties[status].get("select", {}).get("options", [])
            done = frozenset(o["name"] for o in options if o.get("name", "").strip().lower() == "done")
    waiting = next((o["name"] for o in options if "waiting" in o.get("name", "").lower()), "")
    tags = first("multi_select")
    tag_names = frozenset(
        o.get("name", "") for o in (properties[tags].get("multi_select", {}).get("options", []) if tags else [])
    )
    in_progress = _in_group(properties[status], kind, "in progress") if status else frozenset()
    return Schema(title, status, kind, done, waiting, tags, tag_names, first("date"), in_progress)


def _in_group(prop: Mapping[str, Any], kind: str, group: str) -> frozenset[str]:
    """Status values in the named group, or select values with that name."""
    spec = prop.get(kind, {})
    options = spec.get("options", [])
    if kind == "select":
        return frozenset(o["name"] for o in options if o.get("name", "").strip().lower() == group)
    ids = {o.get("id"): o.get("name", "") for o in options}
    return frozenset(
        ids.get(option_id, "")
        for g in spec.get("groups", [])
        if str(g.get("name", "")).strip().lower() == group
        for option_id in g.get("option_ids", [])
    )


@dataclass(frozen=True)
class Task:
    title: str
    status: str = ""
    tags: tuple[str, ...] = ()
    due: date | None = None
    edited: str = ""
    url: str = ""

    @property
    def waiting(self) -> bool:
        return "waiting" in self.status.lower() or any(t.lower() == WAITING_TAG.lower() for t in self.tags)

    def line(self) -> str:
        parts = [self.status] if self.status else []
        if self.due:
            parts.append(f"due {spoken_date(self.due)}")
        if self.tags:
            parts.append("tags: " + ", ".join(self.tags))
        return f"- {self.title}" + (f" ({'; '.join(parts)})" if parts else "")


def spoken_date(day: date) -> str:
    return f"{day:%a %b} {day.day}"


def task_from(page: Mapping[str, Any], schema: Schema) -> Task:
    props = page.get("properties", {})

    def value(name: str) -> Any:
        return props.get(name, {}) if name else {}

    title = "".join(t.get("plain_text", "") for t in value(schema.title).get("title", [])).strip()
    status = (value(schema.status).get(schema.status_kind) or {}).get("name", "") if schema.status else ""
    tags = tuple(t.get("name", "") for t in value(schema.tags).get("multi_select", []) or [])
    start = (value(schema.due).get("date") or {}).get("start", "") if schema.due else ""
    due = date.fromisoformat(start[:10]) if start else None
    return Task(title or "(untitled)", status, tags, due, page.get("last_edited_time", ""), page.get("url", ""))


def ordered(tasks: list[Task]) -> list[Task]:
    """Due date first (none last), then the most recently edited."""
    by_edit = sorted(tasks, key=lambda t: t.edited, reverse=True)
    return sorted(by_edit, key=lambda t: (t.due is None, t.due or date.max))


def database_id(text: str) -> str:
    """The 32-hex id from a Notion URL or id, with dashes."""
    found = re.findall(r"[0-9a-f]{32}", text.replace("-", "").lower())
    if not found:
        raise NotionError(f"ABOGI_NOTION_TASKS is not a Notion database URL or id: {text!r}")
    raw = found[-1]
    return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"


# --- the connector -----------------------------------------------------------


@dataclass
class NotionConnector:
    fetch: Fetch
    database: str = ""  # from ABOGI_NOTION_TASKS; found by search when empty
    today: Callable[[], date] = date.today
    name: str = "notion"
    url: str = API
    _source: tuple[str, Schema] | None = field(default=None, init=False)

    async def source(self) -> tuple[str, Schema]:
        """The task data source's id and shape, read once per process."""
        if self._source is None:
            if self.database:
                db = await self.fetch(f"/databases/{database_id(self.database)}")
                sources = db.get("data_sources", [])
                if not sources:
                    raise NotionError("That Notion database has no data source.")
                source_id = sources[0]["id"]
            else:
                found = await self.fetch(
                    "/search", method="POST", body={"filter": {"property": "object", "value": "data_source"}}
                )
                results = found.get("results", [])
                if not results:
                    raise NotionError(SHARE_HINT)
                if len(results) > 1:
                    names = ", ".join(_plain(r.get("title", [])) or "(untitled)" for r in results)
                    raise NotionError(
                        f"Abogi's Notion connection sees several databases ({names}). Set ABOGI_NOTION_TASKS "
                        "to the task database's URL."
                    )
                source_id = results[0]["id"]
            shape = await self.fetch(f"/data_sources/{source_id}")
            self._source = (source_id, schema_from(shape.get("properties", {})))
        return self._source

    async def open_tasks(self, tag: str = "") -> list[Task]:
        source_id, schema = await self.source()
        if tag and not schema.tags:
            return []
        filters: list[dict[str, Any]] = [
            {"property": schema.status, schema.status_kind: {"does_not_equal": name}} for name in sorted(schema.done)
        ]
        if tag and schema.tags:
            filters.append({"property": schema.tags, "multi_select": {"contains": tag}})
        body: dict[str, Any] = {"page_size": 100}
        if filters:
            body["filter"] = {"and": filters}
        tasks: list[Task] = []
        while len(tasks) < MAX_ROWS:
            page = await self.fetch(f"/data_sources/{source_id}/query", method="POST", body=body)
            tasks.extend(task_from(row, schema) for row in page.get("results", []))
            if not page.get("has_more") or not page.get("next_cursor"):
                break
            body = {**body, "start_cursor": page["next_cursor"]}
        return ordered([t for t in tasks if t.status not in schema.done])

    # --- tools ---------------------------------------------------------------

    async def tools(self) -> list[Tool]:
        return [
            Tool(
                "list_tasks",
                "List the owner's open Notion tasks (what the owner owes, and what others owe the owner), "
                "soonest due first. Narrow by a tag, by tasks waiting on someone else, or by due within N days.",
                {
                    "type": "object",
                    "properties": {
                        "tag": {"type": "string", "description": "Only tasks with this tag."},
                        "waiting": {"type": "boolean", "description": "Only tasks waiting on someone else."},
                        "due_within_days": {
                            "type": "integer",
                            "minimum": 0,
                            "description": "Only tasks due within this many days, overdue included.",
                        },
                    },
                },
                self._run_list,
            ),
            Tool(
                "add_notion_task",
                "Add a task to the owner's Notion, for example a promise from a call. Needs the owner's "
                "approval. Abogi never edits or closes a task; the owner does that in Notion.",
                {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "due": {"type": "string", "description": "Due date, YYYY-MM-DD."},
                        "tags": {"type": "array", "items": {"type": "string"}},
                        "waiting_on": {"type": "string", "description": "The person the owner is waiting on."},
                    },
                    "required": ["title"],
                },
                self._run_add,
                outward=True,
                read_back=self._read_back_add,
            ),
        ]

    async def _run_list(self, arguments: dict[str, Any]) -> str:
        return await self.list_tasks(
            str(arguments.get("tag") or ""), bool(arguments.get("waiting")), arguments.get("due_within_days")
        )

    async def list_tasks(self, tag: str = "", waiting: bool = False, due_within_days: int | None = None) -> str:
        tasks = await self.open_tasks(tag)
        if waiting:
            tasks = [t for t in tasks if t.waiting]
        if due_within_days is not None:
            last = self.today() + timedelta(days=int(due_within_days))
            tasks = [t for t in tasks if t.due is not None and t.due <= last]
        if not tasks:
            return "No open Notion tasks match."
        lines = [t.line() for t in tasks[:MAX_LINES]]
        if len(tasks) > MAX_LINES:
            lines.append(f"…and {len(tasks) - MAX_LINES} more.")
        return "\n".join(lines)

    async def _run_add(self, arguments: dict[str, Any]) -> str:
        return await self.add_task(**_add_arguments(arguments))

    async def _read_back_add(self, arguments: dict[str, Any]) -> str:
        args = _add_arguments(arguments)
        text = f"Add a Notion task: '{args['title']}'"
        if args["due"]:
            text += f", due {spoken_date(date.fromisoformat(args['due']))}"
        if args["tags"]:
            text += ", tagged " + ", ".join(args["tags"])
        if args["waiting_on"]:
            text += f", waiting on {args['waiting_on']}"
        return text + "."

    async def page_body(self, title: str, due: str = "", tags: list[str] | None = None, waiting_on: str = "") -> dict:
        """The new page's body (spec decisions 5 and 6)."""
        source_id, schema = await self.source()
        tags = list(tags or [])
        status = ""
        if waiting_on:
            if schema.waiting:
                status = schema.waiting
            else:
                tags.append(WAITING_TAG)
                title = f"{title} (waiting on {waiting_on})"
        properties: dict[str, Any] = {schema.title: {"title": [{"text": {"content": title}}]}}
        if due:
            if not schema.due:
                raise NotionError("The task database has no date property for a due date.")
            properties[schema.due] = {"date": {"start": date.fromisoformat(due).isoformat()}}
        if tags:
            if not schema.tags:
                raise NotionError("The task database has no tags property.")
            properties[schema.tags] = {"multi_select": [{"name": t} for t in dict.fromkeys(tags)]}
        if status:
            properties[schema.status] = {schema.status_kind: {"name": status}}
        return {"parent": {"type": "data_source_id", "data_source_id": source_id}, "properties": properties}

    async def add_task(self, title: str, due: str = "", tags: list[str] | None = None, waiting_on: str = "") -> str:
        body = await self.page_body(title, due, tags, waiting_on)
        page = await self.fetch("/pages", method="POST", body=body, retry=False)
        return f"Added the Notion task '{title}'." + (f" {page['url']}" if page.get("url") else "")

    # --- the briefing ----------------------------------------------------------

    async def briefing_line(self, now: datetime | None = None) -> str:
        """One line for the morning briefing (spec decision 7)."""
        today = now.date() if now else self.today()
        tasks = await self.open_tasks()
        overdue = [t for t in tasks if t.due and t.due < today]
        due_today = [t for t in tasks if t.due == today]
        waiting = sum(1 for t in tasks if t.waiting)
        parts = []
        if overdue or due_today:
            names = [f"{t.title} (overdue)" for t in overdue] + [t.title for t in due_today]
            more = len(names) - BRIEF_NAMES
            parts.append(
                f"{len(overdue)} overdue, {len(due_today)} due today: "
                + ", ".join(names[:BRIEF_NAMES])
                + (f" and {more} more" if more > 0 else "")
            )
        else:
            parts.append("nothing overdue or due today")
        if waiting:
            parts.append(f"{waiting} waiting on others")
        return "Notion: " + "; ".join(parts) + "."


def _add_arguments(arguments: Mapping[str, Any]) -> dict[str, Any]:
    title = str(arguments.get("title") or "").strip()
    if not title:
        raise NotionError("A Notion task needs a title.")
    due = str(arguments.get("due") or "").strip()
    if due:
        date.fromisoformat(due)  # a bad date fails before the owner is asked
    tags = [str(t).strip() for t in arguments.get("tags") or [] if str(t).strip()]
    return {"title": title, "due": due, "tags": tags, "waiting_on": str(arguments.get("waiting_on") or "").strip()}


def _plain(rich: list[Mapping[str, Any]]) -> str:
    return "".join(r.get("plain_text", "") for r in rich).strip()


def build_notion_connector(env: Mapping[str, str]) -> NotionConnector | None:
    """The connector when a Notion token is configured, else None."""
    token = env.get("ABOGI_NOTION_TOKEN", "").strip()
    database = env.get("ABOGI_NOTION_TASKS", "").strip()
    if token:
        async def provider() -> str:
            return token
    else:
        vault = (env.get("ABOGI_NOTION_TOKEN_VAULT") or "").strip()
        if not vault:
            return None
        from abogi.connectors.github import _vault_secret

        provider = _vault_secret(vault, env.get("ABOGI_NOTION_TOKEN_SECRET") or "notion-token")
    return NotionConnector(http_fetch(provider), database)
