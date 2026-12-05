"""Handoffs between projects (slice 10): one stage's errand ends where the next one's starts.

A project's notebook entry may say where its handoff documents appear
(`Handoff: <folder>`) and which project receives them (`Hands to: <project>`).
The bot watches that folder; a new `HANDOFF*.md` file, in the folder or one
level below it (one folder per release), becomes an **offer**: Abogi asks
whether to start the next stage and starts it only on the owner's yes,
because a document can appear before the owner considers it final.

A stage is an errand in the receiving project. Where the stage stands is read
from a `STATUS.md` the stage keeps in that release's folder, never from its
transcript:

    Stage: preproduction
    Next gate: approve the visuals
    Gate date: 2026-12-20
    Done: no

Nothing about any particular kind of project is written here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PATTERN = "HANDOFF*.md"
STATUS = "STATUS.md"
OFFERED, STARTED = "offered", "started"


@dataclass(frozen=True)
class Status:
    stage: str = ""
    next_gate: str = ""
    gate_date: date | None = None
    done: bool = False


def parse_status(text: str) -> Status | None:
    """The status file's lines, or None when it has none of them."""
    found: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"^\s*[-*]?\s*(Stage|Next gate|Gate date|Done)\s*:\s*(.*?)\s*$", line, re.IGNORECASE)
        if match:
            found.setdefault(match.group(1).lower(), match.group(2))
    if not found:
        return None
    try:
        when = date.fromisoformat(found.get("gate date", "")[:10]) if found.get("gate date") else None
    except ValueError:
        when = None
    return Status(
        stage=found.get("stage", ""),
        next_gate="" if found.get("next gate", "").lower() in ("", "none", "-") else found["next gate"],
        gate_date=when,
        done=found.get("done", "").lower() in ("yes", "true", "done"),
    )


def gate_line(release: str, status: Status | None, today: date) -> str:
    """One line for the briefing and the board; empty when nothing waits on the owner."""
    if status is None:
        return f"{release}: no readable {STATUS}, so I can't tell where it stands."
    if status.done or not status.next_gate:
        return ""
    if status.gate_date is None:
        return f"{release}: {status.next_gate} (no date set)."
    days = (status.gate_date - today).days
    if days < 0:
        return (f"{release}: {status.next_gate} was due {status.gate_date.isoformat()} and the status has not "
                "moved; the stage may have failed.")
    when = "today" if days == 0 else f"{days} day{'s' if days != 1 else ''} before {status.gate_date.isoformat()}"
    return f"{release}: {status.next_gate}, {when}."


def find_handoffs(folder: Path) -> list[Path]:
    """Handoff documents in the folder or one level below it, oldest first."""
    if not folder.is_dir():
        return []
    found = [*folder.glob(PATTERN), *folder.glob(f"*/{PATTERN}")]
    return sorted((p for p in found if p.is_file()), key=lambda p: p.stat().st_mtime)


def release_of(handoff: Path, watched: Path) -> str:
    """The release a handoff belongs to: its folder's name, or the file's when it sits in the watched folder."""
    return handoff.stem if handoff.parent == watched else handoff.parent.name


def find_status(folder: Path, release: str) -> Path | None:
    """The receiving project's STATUS.md for a release: in a folder named after it, up to three levels down."""
    root = Path(folder)
    for depth in ("", "*/", "*/*/"):
        for candidate in root.glob(f"{depth}{release}/{STATUS}"):
            if candidate.is_file():
                return candidate
    return None


def stage_opening(release: str, handoff_path: str, handoff_text: str, entry: str, lessons: str) -> str:
    """The first message of a stage errand: the handoff document itself, written for a reader with no context."""
    from abogi.errands import opening

    job = f"the next stage of {release}, as the handoff document below describes"
    parts = [
        opening(job, entry, lessons),
        f"Work in this project's own folder. Never delete or overwrite a file under another release's folder. "
        f"Keep a file {STATUS} in this release's folder (a folder named {release}) with these lines, updated "
        "whenever the stage moves:\nStage: <where it is>\nNext gate: <what needs the owner next, or none>\n"
        "Gate date: <YYYY-MM-DD the gate protects>\nDone: <yes or no>",
        "Stop at every point the handoff says needs the owner first (approvals, a spend cap, publishing), "
        "with QUESTION. Never set or raise a spend cap yourself. Start a long render in the background and "
        "end your turn; Abogi reads STATUS.md meanwhile. Give images to approve as file paths.",
        f"The handoff document ({handoff_path}):\n\n{handoff_text.strip()}",
    ]
    return "\n\n".join(parts)

