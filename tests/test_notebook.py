"""The Notebook: format, matching, changes through the loop, and drafting from folders."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from abogi.core.loop import run_turn
from abogi.notebook import (
    MAX_CHARS,
    PEOPLE,
    PROJECTS,
    SECRETS,
    Entry,
    Notebook,
    check,
    find,
    parse,
    render,
)
from abogi.notebook_draft import Channel, FolderFacts, draft, entry_from, repository
from abogi.profile import FileStore

NOW = datetime(2026, 12, 4, 12, tzinfo=UTC)

SAVED = """# Projects

## Example Shop
- Also called: the shop, shop site
- Folder: ~/projects/example-shop
- Machine: home
- Site: https://shop.example.com
- Status: active

## Mix Studio
- Folder: laptop, through Hermes
- Favourite: kept as written
- Status: inactive
"""


def notebook(tmp_path, projects=SAVED):
    store = FileStore(tmp_path)
    if projects:
        store.set(SECRETS[PROJECTS], projects)
    return Notebook(store), store


# --- format and matching -------------------------------------------------------------------


def test_entries_parse_and_render_back_the_same():
    entries = parse(SAVED)
    assert [e.name for e in entries] == ["Example Shop", "Mix Studio"]
    assert entries[1].fields["Favourite"] == "kept as written"
    assert render(PROJECTS, entries) == SAVED


def test_an_entry_is_found_by_any_name_ignoring_case_and_spaces():
    entries = parse(SAVED)
    assert [e.name for e in find(entries, "SHOP SITE")[0]] == ["Example Shop"]
    assert [e.name for e in find(entries, "mix-studio")[0]] == ["Mix Studio"]


def test_a_misheard_name_finds_the_close_spelling():
    assert [e.name for e in find(parse(SAVED), "example shopp")[0]] == ["Example Shop"]


def test_no_match_gives_the_closest_names():
    found, nearest = find(parse(SAVED), "mix stereo")
    assert found == [] and nearest == ["Mix Studio"]


async def test_looking_up_shows_the_entry_or_asks_which(tmp_path):
    book, _ = notebook(tmp_path, SAVED + "\n## Example Shoe\n- Status: active\n")
    assert (await book.look_up("the shop")).startswith("## Example Shop\n- Also called")
    assert await book.look_up("example sho") == "Which one? Example Shop, Example Shoe"
    assert await book.look_up("payroll") == "No projects entry for 'payroll'."


async def test_listing_projects_says_active_or_inactive(tmp_path):
    book, _ = notebook(tmp_path)
    assert await book.list_projects() == "- Example Shop (active)\n- Mix Studio (inactive)"
    empty, _ = notebook(tmp_path / "empty", projects="")
    assert "python -m abogi.notebook draft" in await empty.list_projects()


# --- changing and forgetting ----------------------------------------------------------------


async def test_setting_a_field_says_the_old_and_new_value(tmp_path):
    book, store = notebook(tmp_path)
    assert await book.note(PROJECTS, "the shop", "site", "https://example.com") == (
        "Changed Example Shop's Site to 'https://example.com' (was 'https://shop.example.com')."
    )
    assert "- Site: https://example.com" in store.get(SECRETS[PROJECTS])
    assert await book.note(PROJECTS, "mix studio", "Discord", "#mix") == "Changed Mix Studio's Discord to '#mix' (was empty)."
    assert await book.note(PROJECTS, "mix studio", "discord", "") == "Removed Mix Studio's Discord (was '#mix')."


async def test_a_new_name_adds_an_entry_and_people_work_the_same(tmp_path):
    book, store = notebook(tmp_path)
    assert await book.note(PEOPLE, "Sam Example", "Role", "client") == "Added Sam Example to the people notebook, with Role: client."
    assert parse(store.get(SECRETS[PEOPLE]))[0].fields == {"Role": "client"}


async def test_a_change_past_the_size_limit_is_refused(tmp_path):
    book, store = notebook(tmp_path)
    reply = await book.note(PROJECTS, "the shop", "Notes", "x" * MAX_CHARS)
    assert reply.startswith("Not changed: the projects notebook would pass 25,000 characters")
    assert store.get(SECRETS[PROJECTS]) == SAVED


async def test_forgetting_deletes_one_entry(tmp_path):
    book, store = notebook(tmp_path)
    assert await book.forget(PROJECTS, "mix studio") == "Deleted the projects entry for Mix Studio."
    assert [e.name for e in parse(store.get(SECRETS[PROJECTS]))] == ["Example Shop"]


# --- through the loop: a change runs alone, a deletion is held -------------------------------------------


class Item(SimpleNamespace):
    def model_dump(self, exclude_none=True):
        return dict(vars(self))


def reply(content):
    return SimpleNamespace(output=[Item(type="message", role="assistant", content=content)], output_text=content)


def call(name, arguments):
    return SimpleNamespace(
        output=[Item(type="function_call", call_id="c1", name=name, arguments=json.dumps(arguments))], output_text=""
    )


class FakeModel:
    def __init__(self, *script):
        self.script = list(script)
        self.responses = self

    async def create(self, **request):
        return self.script.pop(0) if len(self.script) > 1 else self.script[0]


async def test_a_change_runs_without_approval_and_is_reported_as_ran_alone(tmp_path):
    book, store = notebook(tmp_path)
    held, alone = [], []
    model = FakeModel(call("note_in_notebook", {"name": "the shop", "field": "Client", "value": "Sam Example"}), reply("Done."))
    await run_turn(model, "m", "i", [], book.tools(), hold=lambda c, r: held.append(r), ran_alone=lambda r, o: alone.append((r, o)))
    assert held == []
    assert alone == [("Set the shop's Client in the notebook.", "Changed Example Shop's Client to 'Sam Example' (was empty).")]
    assert "- Client: Sam Example" in store.get(SECRETS[PROJECTS])


async def test_deleting_an_entry_waits_for_approval(tmp_path):
    book, store = notebook(tmp_path)
    held = []
    model = FakeModel(call("forget_notebook_entry", {"name": "mix studio"}), reply("Say Abogi, approve."))
    await run_turn(model, "m", "i", [], book.tools(), hold=lambda c, r: held.append(r))
    assert held == ["Delete the notebook entry for mix studio (projects)."]
    assert store.get(SECRETS[PROJECTS]) == SAVED


# --- drafting -------------------------------------------------------------------------------


def facts(name, days_idle=1, remote="", site=""):
    touched = NOW - timedelta(days=days_idle)
    return FolderFacts(name, f"~/projects/{name}", touched, remote, touched if remote else None, site)


CHANNELS = [Channel("example-shop", "Projects"), Channel("ga4-example-shop", "Briefings"), Channel("old-site", "Archive 2025")]


def test_repository_names_are_written_the_same_way():
    assert repository("git@github.com:example/example-shop.git") == "github.com/example/example-shop"
    assert repository("https://github.com/example/example-shop.git") == "github.com/example/example-shop"


def test_a_folder_becomes_an_entry_with_only_what_matched():
    entry = entry_from(facts("example-shop", remote="git@github.com:example/example-shop.git", site="https://example.com"), CHANNELS, NOW)
    assert entry.fields == {
        "Folder": "~/projects/example-shop",
        "Machine": "home",
        "Discord": "#example-shop",
        "Analytics": "#ga4-example-shop",
        "Repository": "github.com/example/example-shop",
        "Site": "https://example.com",
        "Status": "active",
    }
    assert entry_from(facts("scratch"), CHANNELS, NOW).fields == {"Folder": "~/projects/scratch", "Machine": "home", "Status": "active"}


def test_old_or_archived_projects_are_drafted_inactive():
    assert entry_from(facts("dusty", days_idle=91), CHANNELS, NOW).fields["Status"] == "inactive"
    assert entry_from(facts("old-site"), CHANNELS, NOW).fields["Status"] == "inactive"


def test_a_rerun_keeps_the_owners_edits_and_proposes_status_changes():
    saved = parse(SAVED)
    text, changes = draft([facts("example-shop", days_idle=120, remote="git@github.com:example/example-shop.git"), facts("new-thing")], CHANNELS, saved, NOW)
    entries = {e.name: e for e in parse(text)}
    shop = entries["Example Shop"]
    assert shop.fields["Site"] == "https://shop.example.com"  # the owner's, not replaced
    assert shop.fields["Repository"] == "github.com/example/example-shop"  # filled in, it was missing
    assert shop.fields["Status"] == "inactive"
    assert changes == ["Example Shop: active -> inactive"]
    assert "Example Shop: active -> inactive" in text.split("# Projects")[0]
    assert "Mix Studio" in entries and "new-thing" in entries
    assert check(text) is None


def test_a_draft_that_cannot_be_saved_says_why():
    assert check("# Projects\n") == "it has no entries (each starts with a '## Name' line)."
    assert check("## A\n- Also called: b\n\n## B\n").startswith("two entries share a name: b")
    assert check("## A\n" + "x" * MAX_CHARS).startswith("keep it under 25,000 characters")


def test_an_entry_renders_without_empty_fields():
    assert Entry("A", {"Site": "", "Status": "active"}).render() == "## A\n- Status: active"
