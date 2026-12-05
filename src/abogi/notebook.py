"""The Notebook: what Abogi knows about the owner's projects and the people they work with.

Two Markdown documents in the Profile's store (`abogi-notebook-projects`,
`abogi-notebook-people`), never in this repository. Each entry is a heading
and one line per field:

    ## Example Shop
    - Also called: the shop, shop site
    - Folder: ~/projects/example-shop
    - Machine: home
    - Repository: github.com/example/example-shop
    - Status: active

Unlike the Profile, the Notebook is not added to every turn: Abogi looks an
entry up by any of its names. Changing a field runs without approval, since
only the owner sees the Notebook (ADR 0005), and Abogi says what it changed;
deleting an entry waits for "Abogi, approve". The owner drafts the project
entries once from `~/projects` with `python -m abogi.notebook draft`.
"""

from __future__ import annotations

import asyncio
import difflib
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from abogi.core.loop import Tool

PROJECTS, PEOPLE = "projects", "people"
SECRETS = {PROJECTS: "abogi-notebook-projects", PEOPLE: "abogi-notebook-people"}
TITLES = {PROJECTS: "# Projects", PEOPLE: "# People"}
FIELDS = {
    PROJECTS: ["Also called", "Folder", "Machine", "Discord", "Analytics", "Repository", "Site", "Client", "Notion",
               "Handoff", "Hands to", "Workspace", "Tool", "Status"],
    PEOPLE: ["Also called", "Role", "Email", "Discord", "Projects", "Notes"],
}
MAX_CHARS = 25_000
CLOSE = 0.8
ACTIVE, INACTIVE = "active", "inactive"
FIELD_LINE = re.compile(r"^-\s*([^:]+?)\s*:\s*(.*)$")


@dataclass
class Entry:
    name: str
    fields: dict[str, str] = field(default_factory=dict)

    def names(self) -> list[str]:
        also = self.fields.get("Also called", "")
        return [self.name, *(n.strip() for n in also.split(",") if n.strip())]

    @property
    def active(self) -> bool:
        return self.fields.get("Status", ACTIVE).strip().lower() != INACTIVE

    def render(self) -> str:
        lines = [f"## {self.name}"]
        lines += [f"- {key}: {value}" for key, value in self.fields.items() if value.strip()]
        return "\n".join(lines)


def parse(text: str | None) -> list[Entry]:
    """Entries in a Notebook document, in order. Lines outside an entry are dropped."""
    entries: list[Entry] = []
    for line in (text or "").splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            entries.append(Entry(stripped[3:].strip()))
        elif entries and (match := FIELD_LINE.match(stripped)):
            entries[-1].fields[match.group(1)] = match.group(2).strip()
    return entries


def render(kind: str, entries: list[Entry]) -> str:
    return "\n\n".join([TITLES[kind], *(e.render() for e in entries)]) + "\n"


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def find(entries: list[Entry], name: str) -> tuple[list[Entry], list[str]]:
    """(matching entries, closest names when none match).

    An exact name or "Also called" name wins, ignoring case, spaces and
    punctuation; otherwise every entry with a name at least 0.8 alike.
    """
    wanted = _plain(name)
    if not wanted:
        return [], []
    exact = [
        e for e in entries
        if wanted in (_plain(n) for n in e.names()) or wanted == _plain(e.fields.get("Discord", ""))
    ]
    if exact:
        return exact, []
    scored = []
    for entry in entries:
        best = max(difflib.SequenceMatcher(None, wanted, _plain(n)).ratio() for n in entry.names())
        scored.append((best, entry))
    close = [e for score, e in sorted(scored, key=lambda s: -s[0]) if score >= CLOSE]
    if close:
        return close, []
    nearest = [e.name for score, e in sorted(scored, key=lambda s: -s[0])[:3] if score >= 0.5]
    return [], nearest


def _field_name(kind: str, given: str) -> str:
    """The canonical spelling of a field ("site" -> "Site"); unknown fields keep the owner's words."""
    for known in FIELDS[kind]:
        if _plain(known) == _plain(given):
            return known
    return given.strip().capitalize()


class Notebook:
    """The two Notebook documents over the Profile's store (`abogi.profile.Store`)."""

    def __init__(self, store: Any) -> None:
        self._store = store

    async def entries(self, kind: str) -> list[Entry]:
        return parse(await asyncio.to_thread(self._store.get, SECRETS[kind]))

    async def save(self, kind: str, entries: list[Entry]) -> str | None:
        """Save, or say why not (too large)."""
        text = render(kind, entries)
        if len(text) > MAX_CHARS:
            return f"the {kind} notebook would pass {MAX_CHARS:,} characters; tidy it with: abogi notebook edit {kind}"
        await asyncio.to_thread(self._store.set, SECRETS[kind], text)
        return None

    async def look_up(self, name: str, kind: str = PROJECTS) -> str:
        try:
            entries = await self.entries(kind)
        except Exception as error:  # noqa: BLE001
            return f"The notebook is unavailable ({type(error).__name__})."
        found, nearest = find(entries, name)
        if len(found) == 1:
            return found[0].render()
        if found:
            return "Which one? " + ", ".join(e.name for e in found)
        hint = f" The closest: {', '.join(nearest)}." if nearest else ""
        return f"No {kind} entry for {name!r}.{hint}"

    async def list_projects(self) -> str:
        try:
            entries = await self.entries(PROJECTS)
        except Exception as error:  # noqa: BLE001
            return f"The notebook is unavailable ({type(error).__name__})."
        if not entries:
            return "No projects in the notebook yet. The owner drafts them with: python -m abogi.notebook draft"
        return "\n".join(f"- {e.name} ({ACTIVE if e.active else INACTIVE})" for e in entries)

    async def note(self, kind: str, name: str, field_name: str, value: str) -> str:
        """Set one field, creating the entry if it is new; says the old and new value."""
        name, value = " ".join(name.split()), " ".join(value.split())
        if not name or not field_name.strip():
            return "Not changed: say which entry and which field."
        key = _field_name(kind, field_name)
        try:
            entries = await self.entries(kind)
            found, _ = find(entries, name)
            if len(found) > 1:
                return "Not changed. Which one? " + ", ".join(e.name for e in found)
            if found:
                entry, created = found[0], False
            else:
                entry, created = Entry(name), True
                entries.append(entry)
            old = entry.fields.get(key, "")
            if value:
                entry.fields[key] = value
            else:
                entry.fields.pop(key, None)
            problem = await self.save(kind, entries)
        except Exception as error:  # noqa: BLE001
            return f"Not changed ({type(error).__name__}: {str(error)[:120]})."
        if problem:
            return f"Not changed: {problem}."
        if created:
            return f"Added {entry.name} to the {kind} notebook, with {key}: {value}."
        if not value:
            return f"Removed {entry.name}'s {key} (was {old!r})."
        was = f"was {old!r}" if old else "was empty"
        return f"Changed {entry.name}'s {key} to {value!r} ({was})."

    async def forget(self, kind: str, name: str) -> str:
        try:
            entries = await self.entries(kind)
            found, _ = find(entries, name)
            if len(found) != 1:
                return f"Not deleted: {'several entries match' if found else 'no entry matches'} {name!r}."
            entries.remove(found[0])
            problem = await self.save(kind, entries)
        except Exception as error:  # noqa: BLE001
            return f"Not deleted ({type(error).__name__})."
        return f"Not deleted: {problem}." if problem else f"Deleted the {kind} entry for {found[0].name}."

    def tools(self) -> list[Tool]:
        kind_schema = {"type": "string", "enum": [PROJECTS, PEOPLE], "description": "default projects"}

        def kind_of(arguments: dict[str, Any]) -> str:
            return PEOPLE if arguments.get("kind") == PEOPLE else PROJECTS

        async def look_up(arguments: dict[str, Any]) -> str:
            return await self.look_up(str(arguments.get("name", "")), kind_of(arguments))

        async def list_projects(arguments: dict[str, Any]) -> str:
            return await self.list_projects()

        async def note(arguments: dict[str, Any]) -> str:
            return await self.note(
                kind_of(arguments), str(arguments.get("name", "")), str(arguments.get("field", "")),
                str(arguments.get("value", "")),
            )

        def note_read_back(arguments: dict[str, Any]) -> str:
            return f"Set {arguments.get('name')}'s {arguments.get('field')} in the notebook."

        async def forget(arguments: dict[str, Any]) -> str:
            return await self.forget(kind_of(arguments), str(arguments.get("name", "")))

        def forget_read_back(arguments: dict[str, Any]) -> str:
            return f"Delete the notebook entry for {arguments.get('name')} ({kind_of(arguments)})."

        def only_the_owner_sees_it(arguments: dict[str, Any]) -> bool:
            return False

        named = {"type": "object", "properties": {"name": {"type": "string"}, "kind": kind_schema}, "required": ["name"]}
        return [
            Tool(
                "look_up_notebook",
                "Find the owner's notebook entry for a project (its folder, machine, Discord channel, repository, "
                "site, client) or a person, by any name they use; also for 'show me the entry for'. The name may "
                "be misheard: if it asks which one, ask the owner.",
                named,
                look_up,
            ),
            Tool(
                "list_projects",
                "List the projects in the owner's notebook, each active or inactive.",
                {"type": "object", "properties": {}},
                list_projects,
            ),
            Tool(
                "note_in_notebook",
                "Set one field of a notebook entry when the owner tells you something about a project or person "
                f"(fields for projects: {', '.join(FIELDS[PROJECTS])}; for people: {', '.join(FIELDS[PEOPLE])}). "
                "Creates the entry if it is new; an empty value removes the field. Tell the owner what changed.",
                {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "field": {"type": "string"},
                        "value": {"type": "string"},
                        "kind": kind_schema,
                    },
                    "required": ["name", "field", "value"],
                },
                note,
                outward=True,
                read_back=note_read_back,
                is_outward=only_the_owner_sees_it,
            ),
            Tool(
                "forget_notebook_entry",
                "Delete a whole notebook entry, only when the owner asks to.",
                named,
                forget,
                outward=True,
                read_back=forget_read_back,
            ),
        ]


# --- owner command: python -m abogi.notebook -----------------------------------------------------


def draft_path(env: Mapping[str, str] | None = None) -> Path:
    from abogi.channels.unasked import owner_data_folder

    return owner_data_folder(env) / "notebook-draft.md"


def main(argv: list[str] | None = None) -> None:
    import argparse
    import subprocess
    import tempfile

    from abogi.profile import build_store

    parser = argparse.ArgumentParser(prog="python -m abogi.notebook", description="Read, draft or edit the Notebook.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("draft", help="draft project entries from ~/projects into history/notebook-draft.md")
    sub.add_parser("confirm", help="save the edited draft as the projects notebook")
    for name in ("show", "edit"):
        command = sub.add_parser(name, help=f"{name} a notebook")
        command.add_argument("kind", nargs="?", choices=[PROJECTS, PEOPLE], default=PROJECTS)
    args = parser.parse_args(argv)
    store = build_store()
    path = draft_path()

    if args.command == "draft":
        from abogi.notebook_draft import draft, gather

        root = Path(os.environ.get("ABOGI_PROJECTS_DIR") or Path.home() / "projects")
        folders, channels = gather(root, os.environ)
        text, changes = draft(folders, channels, parse(store.get(SECRETS[PROJECTS])))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"Drafted {len(parse(text))} projects in {path} ({len(changes)} proposed status changes).")
        print("Correct it, then run: python -m abogi.notebook confirm")
    elif args.command == "confirm":
        if not path.exists():
            sys.exit("No draft. Run: python -m abogi.notebook draft")
        problem = check(path.read_text(encoding="utf-8"))
        if problem:
            sys.exit(f"Not saved: {problem}")
        store.set(SECRETS[PROJECTS], render(PROJECTS, parse(path.read_text(encoding="utf-8"))))
        path.unlink()
        print("Projects notebook saved.")
    elif args.command == "show":
        print(store.get(SECRETS[args.kind]) or f"(no {args.kind} yet)")
    else:
        with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False) as handle:
            handle.write(store.get(SECRETS[args.kind]) or TITLES[args.kind] + "\n")
            temporary = handle.name
        subprocess.run([os.environ.get("EDITOR", "nano"), temporary], check=False)
        text = Path(temporary).read_text()
        os.unlink(temporary)
        problem = check(text)
        if problem:
            sys.exit(f"Not saved: {problem}")
        store.set(SECRETS[args.kind], text)
        print("Notebook saved.")


def check(text: str) -> str | None:
    """Why a Notebook document cannot be saved, or None."""
    if len(text) > MAX_CHARS:
        return f"keep it under {MAX_CHARS:,} characters (it has {len(text):,})."
    entries = parse(text)
    if not entries:
        return "it has no entries (each starts with a '## Name' line)."
    names = [_plain(n) for e in entries for n in e.names()]
    repeated = sorted({n for n in names if names.count(n) > 1})
    if repeated:
        return f"two entries share a name: {', '.join(repeated)}."
    return None


if __name__ == "__main__":
    main()
