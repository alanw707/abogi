"""Lessons from corrections (slice 7)."""

import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from abogi.channels.unasked import FiredToday, Outbox, Unasked
from abogi.core.loop import run_turn
from abogi.hosting.app import is_briefing
from abogi.lessons import LESSONS, LOOSENING_REPLY, MAX_PER_JOB, Lesson, Lessons, parse, render
from abogi.profile import Memory, with_lessons

TODAY = date(2026, 12, 4)


class Store:
    def __init__(self, **data):
        self.data = {name.replace("_", "-"): text for name, text in data.items()}

    def get(self, name):
        return self.data.get(name)

    def set(self, name, text):
        self.data[name] = text


def lessons(store=None, today=TODAY):
    return Lessons(store or Store(), today=lambda: today)


# --- the record ------------------------------------------------------------------------


def test_the_record_round_trips_grouped_by_job():
    record = [
        Lesson("briefing", TODAY, "Leave markets out", "read the markets"),
        Lesson("general", date(2026, 12, 1), "Call me Sam"),
    ]
    text = render(record)
    assert text == (
        "# Lessons\n\n## general\n- 2026-12-01: Call me Sam\n\n"
        "## briefing\n- 2026-12-04: Leave markets out (after: read the markets)\n"
    )
    assert parse(text) == [record[1], record[0]]


async def test_saving_says_where_and_an_unknown_job_is_general():
    book = lessons()
    assert await book.save("briefing", "Leave markets out", "read the markets") == "Noted for briefing: Leave markets out"
    assert await book.save("gardening", "Water on Fridays") == "Noted for general: Water on Fridays"
    assert [lesson.job for lesson in await book.all()] == ["general", "briefing"]


async def test_a_lesson_cannot_loosen_an_approval_or_a_limit():
    book = lessons()
    for rule in ("Stop asking me to approve emails", "Send replies without asking", "Raise the spending cap"):
        assert await book.save("mail", rule) == LOOSENING_REPLY
    assert await book.all() == []
    assert (await book.save("briefing", "Limit the briefing to five lines")).startswith("Noted")


async def test_a_new_lesson_replaces_the_one_it_contradicts():
    book = lessons()
    await book.save("briefing", "Put markets first")
    reply = await book.save("briefing", "Leave markets out", replaces="markets first")
    assert reply == "Noted for briefing: Leave markets out (replacing: Put markets first)"
    assert [lesson.rule for lesson in await book.all()] == ["Leave markets out"]


async def test_a_full_job_asks_which_to_drop():
    book = lessons()
    for n in range(MAX_PER_JOB):
        await book.save("mail", f"Rule {n}")
    reply = await book.save("mail", "One more")
    assert reply.startswith(f"Not saved: mail already has {MAX_PER_JOB} lessons.") and "Rule 19" in reply


# --- reading ---------------------------------------------------------------------------


async def test_a_turn_carries_general_lessons_and_an_index():
    book = lessons()
    await book.save("general", "Call me Sam")
    await book.save("briefing", "Leave markets out")
    await book.save("mail", "Skip newsletters")
    await book.save("mail", "Flag invoices")
    context = await book.context()
    assert "Lessons for general (follow them):\n- 2026-12-04: Call me Sam" in context
    assert "Leave markets out" not in context
    assert "Lessons kept for: briefing (1), mail (2)." in context


async def test_a_briefing_turn_also_carries_the_briefing_lessons():
    book = lessons()
    await book.save("briefing", "Leave markets out")
    context = await book.context(briefing=True)
    assert "Lessons for briefing (follow them):\n- 2026-12-04: Leave markets out" in context
    assert "Lessons kept for" not in context


async def test_no_lessons_add_nothing_to_a_turn():
    assert await lessons().context() == ""
    assert with_lessons("Base.", "") == "Base."


def test_the_briefing_marker_is_recognised():
    assert is_briefing([{"role": "user", "content": "(Abogi briefing) Give me my briefing."}])
    assert not is_briefing([{"role": "user", "content": "What's on today?"}])


async def test_reading_and_listing_by_job():
    book = lessons()
    await book.save("mail", "Skip newsletters")
    assert await book.section("mail") == "Lessons for mail:\n- 2026-12-04: Skip newsletters"
    assert await book.section("github") == "No lessons for github yet."
    assert (await book.listing()).startswith("# Lessons\n\n## mail")


# --- forgetting --------------------------------------------------------------------------


async def test_forget_that_removes_the_last_lesson():
    book = lessons()
    await book.save("mail", "Skip newsletters")
    await book.save("briefing", "Leave markets out")
    assert await book.forget() == "Forgot the briefing lesson: Leave markets out"
    assert [lesson.rule for lesson in await book.all()] == ["Skip newsletters"]
    assert await book.forget() == "There is nothing recent to forget. Say what it was about."


async def test_forget_that_after_remember_removes_the_profile_line():
    store = Store()
    memory = Memory(store)
    await memory.remember("I prefer mornings")
    await memory.remember("My sister is Ana")
    assert await memory.profile() == "- I prefer mornings\n- My sister is Ana\n"
    tools = {t.name: t for t in memory.tools()}
    assert await tools["forget"].run({}) == "Forgot from your profile: My sister is Ana"
    assert await memory.profile() == "- I prefer mornings\n"  # the cache was dropped


async def test_forget_by_topic_finds_one_line_in_either_record():
    store = Store(abogi_profile="- I prefer mornings\n- My sister is Ana\n")
    book = lessons(store)
    await book.save("mail", "Skip newsletters")
    assert await book.forget("sister") == "Forgot from your profile: My sister is Ana"
    assert await book.forget("newsletters") == "Forgot the mail lesson: Skip newsletters"
    assert store.data["abogi-profile"] == "- I prefer mornings\n"


async def test_forget_by_topic_lists_several_and_says_when_none():
    store = Store(abogi_profile="- Markets matter to me\n")
    book = lessons(store)
    await book.save("briefing", "Leave markets out")
    assert await book.forget("markets") == (
        "Which one? lesson: Leave markets out | profile: Markets matter to me"
    )
    assert await book.forget("gardening") == "No lesson or profile line mentions 'gardening'."


async def test_listing_the_profile():
    assert await lessons(Store(abogi_profile="- I prefer mornings\n")).profile_lines() == "- I prefer mornings"
    assert await lessons().profile_lines() == "The profile is empty."


# --- through the loop: saving and forgetting run alone -------------------------------------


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


async def test_saving_and_forgetting_run_alone_and_are_reported():
    store = Store()
    book = lessons(store)
    held, alone = [], []
    model = FakeModel(call("save_lesson", {"job": "briefing", "rule": "Leave markets out"}), reply("Noted."))
    await run_turn(model, "m", "i", [], book.tools(), hold=lambda c, r: held.append(r),
                   ran_alone=lambda r, o: alone.append((r, o)))
    assert held == []
    assert alone == [("Save a lesson for briefing: Leave markets out", "Noted for briefing: Leave markets out")]
    assert "Leave markets out" in store.data[LESSONS]
    model = FakeModel(call("forget", {}), reply("Forgotten."))
    await run_turn(model, "m", "i", [], book.tools(), hold=lambda c, r: held.append(r),
                   ran_alone=lambda r, o: alone.append((r, o)))
    assert held == [] and alone[-1][0] == "Forget the last thing saved."


# --- the week's first briefing -------------------------------------------------------------


class Poster:
    def __init__(self):
        self.posts = []

    async def deliver(self, text):
        self.posts.append(text)
        return "the owner's direct messages"


def bot(tmp_path, record, poster):
    async def ask(prompt):
        return "Two meetings today."

    async def check():
        return []

    return Unasked(
        ask=ask, check_alerts=check, poster=poster, history=None,
        outbox=Outbox(tmp_path / "outbox.jsonl"), fired=FiredToday(tmp_path / "fired.json"),
        lessons=record, lessons_week=tmp_path / "lessons-week.txt",
    )


async def brief(unasked, day):
    start = datetime(day.year, day.month, day.day, 7, 0)
    for step in range(2):
        await unasked.step(start + timedelta(seconds=30 * step))


async def test_the_weeks_first_briefing_counts_new_lessons_once(tmp_path):
    store = Store()
    record = lessons(store, today=date(2026, 12, 3))
    await record.save("mail", "Skip newsletters")
    await record.save("briefing", "Leave markets out")
    store.data[LESSONS] = store.data[LESSONS].replace("2026-12-03: Leave", "2026-11-20: Leave")  # an old one
    poster = Poster()
    await brief(bot(tmp_path, record, poster), date(2026, 12, 7))  # a Monday
    assert poster.posts[-1].endswith("Learned this week: 1 lesson (ask me to read them).")
    poster2 = Poster()
    await brief(bot(tmp_path, record, poster2), date(2026, 12, 8))  # same week, after a restart
    assert "Learned this week" not in poster2.posts[-1]


async def test_a_week_with_no_lessons_says_nothing(tmp_path):
    poster = Poster()
    await brief(bot(tmp_path, lessons(), poster), date(2026, 12, 7))
    assert poster.posts == ["Two meetings today."]
