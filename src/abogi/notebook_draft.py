"""Drafting the Notebook's project entries from the folders in `~/projects` on the home machine.

`gather` is the only part that touches the machine, the hub's Discord server
and GitHub; `draft` is pure. A field with no match is left out, never guessed.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from abogi.notebook import ACTIVE, INACTIVE, PROJECTS, Entry, _plain, render

IDLE_AFTER = timedelta(days=90)
ARCHIVE = "archive"
HEADER = (
    "<!-- Draft of the projects notebook. Correct it, then run: python -m abogi.notebook confirm\n"
    "     Lines that are not '## Name' or '- Field: value' are ignored. -->"
)


@dataclass(frozen=True)
class Channel:
    name: str
    category: str = ""


@dataclass(frozen=True)
class FolderFacts:
    name: str
    folder: str  # as written in the entry, such as ~/projects/example-shop
    modified: datetime
    remote: str = ""
    last_commit: datetime | None = None
    site: str = ""


def repository(remote: str) -> str:
    """`git@github.com:o/r.git` or `https://github.com/o/r.git` -> `github.com/o/r`."""
    remote = remote.strip()
    match = re.match(r"^(?:git@([^:]+):|https?://(?:[^@/]+@)?([^/]+)/)(.+?)(?:\.git)?/?$", remote)
    return f"{match.group(1) or match.group(2)}/{match.group(3)}" if match else remote


def entry_from(facts: FolderFacts, channels: list[Channel], now: datetime) -> Entry:
    fields = {"Folder": facts.folder, "Machine": "home"}
    plain = _plain(facts.name)
    channel = next((c for c in channels if _plain(c.name) == plain), None)
    analytics = next((c for c in channels if c.name.lower().startswith("ga4-") and _plain(c.name[4:]) == plain), None)
    if channel:
        fields["Discord"] = f"#{channel.name}"
    if analytics:
        fields["Analytics"] = f"#{analytics.name}"
    if facts.remote:
        fields["Repository"] = repository(facts.remote)
    if facts.site:
        fields["Site"] = facts.site
    touched = max([facts.modified, *([facts.last_commit] if facts.last_commit else [])])
    archived = bool(channel and ARCHIVE in channel.category.lower())
    fields["Status"] = INACTIVE if archived or now - touched > IDLE_AFTER else ACTIVE
    return Entry(facts.name, fields)


def draft(
    folders: list[FolderFacts], channels: list[Channel], saved: list[Entry], now: datetime | None = None
) -> tuple[str, list[str]]:
    """(the draft document, the proposed status changes).

    Saved entries are kept as the owner left them; a drafted folder fills
    only the fields its saved entry lacks. A status that would change is
    proposed: written in the entry and listed at the top.
    """
    now = now or datetime.now(UTC)
    entries = [Entry(e.name, dict(e.fields)) for e in saved]
    by_folder = {e.fields.get("Folder", ""): e for e in entries if e.fields.get("Folder")}
    by_name = {_plain(e.name): e for e in entries}
    changes = []
    for facts in folders:
        fresh = entry_from(facts, channels, now)
        known = by_folder.get(facts.folder) or by_name.get(_plain(facts.name))
        if known is None:
            entries.append(fresh)
            continue
        for key, value in fresh.fields.items():
            if key == "Status":
                continue
            known.fields.setdefault(key, value)
        was, proposed = known.fields.get("Status", ACTIVE), fresh.fields["Status"]
        if was != proposed:
            changes.append(f"{known.name}: {was} -> {proposed}")
            known.fields["Status"] = proposed
    header = HEADER
    if changes:
        header += "\n<!-- Proposed status changes:\n" + "\n".join(f"     {c}" for c in changes) + " -->"
    return header + "\n\n" + render(PROJECTS, entries), changes


# --- gathering (touches the machine, Discord and GitHub) -----------------------------------------


def gather(root: Path, env: Mapping[str, str]) -> tuple[list[FolderFacts], list[Channel]]:
    folders = [_folder_facts(p) for p in sorted(root.iterdir(), key=lambda p: p.name.lower()) if _is_project(p)]
    return folders, _hub_channels(env)


def _is_project(path: Path) -> bool:
    """A folder, but not a git worktree (its `.git` is a file): that is a copy of another project."""
    return path.is_dir() and not path.name.startswith(".") and not (path / ".git").is_file()


def _folder_facts(path: Path) -> FolderFacts:
    stamps = [path.stat().st_mtime, *(c.stat().st_mtime for c in path.iterdir() if not c.name.startswith(".git"))]
    modified = datetime.fromtimestamp(max(stamps), UTC)
    remote = _git(path, "remote", "get-url", "origin")
    committed = _git(path, "log", "-1", "--format=%cI")
    last_commit = datetime.fromisoformat(committed) if committed else None
    return FolderFacts(path.name, f"~/projects/{path.name}", modified, remote, last_commit, _site(remote))


def _git(path: Path, *args: str) -> str:
    if not (path / ".git").exists():
        return ""
    try:
        done = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _site(remote: str) -> str:
    """The GitHub repository's website field, through `gh` when it is installed and signed in."""
    name = repository(remote)
    if not name.startswith("github.com/") or not shutil.which("gh"):
        return ""
    try:
        done = subprocess.run(
            ["gh", "api", f"repos/{name.removeprefix('github.com/')}", "--jq", ".homepage // \"\""],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _hub_channels(env: Mapping[str, str]) -> list[Channel]:
    """The text channels of the server Abogi's channel is in, with their category names."""
    token, own = (env.get("ABOGI_DISCORD_TOKEN") or "").strip(), (env.get("ABOGI_DISCORD_CHANNEL") or "").strip()
    if not token or not own:
        print("No ABOGI_DISCORD_TOKEN or ABOGI_DISCORD_CHANNEL: Discord channels are left out.")
        return []
    import httpx

    headers = {"Authorization": f"Bot {token}"}
    try:
        guild = httpx.get(f"https://discord.com/api/v10/channels/{own}", headers=headers, timeout=20).json()["guild_id"]
        listed = httpx.get(f"https://discord.com/api/v10/guilds/{guild}/channels", headers=headers, timeout=20).json()
    except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError) as error:
        print(f"Could not read the hub's channels ({type(error).__name__}): Discord channels are left out.")
        return []
    categories = {c["id"]: c["name"] for c in listed if c.get("type") == 4}
    return [Channel(c["name"], categories.get(c.get("parent_id") or "", "")) for c in listed if c.get("type") in (0, 5)]
