"""Research: a cited report from web search, summary aloud, full report in Abogi's channel."""

import json
from types import SimpleNamespace

import anyio

from abogi.connectors.discord import VIEW_CHANNEL, PrivatePoster
from abogi.core.loop import run_turn
from abogi.skills.research import ResearchSkill, hosted_tools, summary_of

REPORT = """Powerwall 3 stores more per unit; the IQ 5P is modular and smaller.
Both qualify for the federal credit.

## Findings
- Powerwall 3 is 13.5 kWh ([tesla.com](https://tesla.com))

## Sources
- https://tesla.com
"""


class Model:
    def __init__(self, text):
        self.text = text
        self.requests = []
        self.responses = self

    async def create(self, **request):
        self.requests.append(request)
        return SimpleNamespace(output_text=self.text, output=[])


class History:
    def __init__(self):
        self.entries = []

    async def record(self, read_back, outcome, when, *, ran_alone=False):
        self.entries.append((read_back, ran_alone))


def discord(private=True):
    """A real PrivatePoster over a fake Discord, so the pieces are Discord's."""
    posts = []

    async def fetch(path, params, *, method="GET", body=None):
        if path == "/users/@me":
            return {"id": "2"}
        if path == "/channels/500":
            overwrites = [{"id": "100", "type": 0, "allow": "0", "deny": str(VIEW_CHANNEL)}]
            if not private:
                overwrites = []
            return {"id": "500", "guild_id": "100", "permission_overwrites": overwrites}
        if path == "/guilds/100":
            return {"id": "100", "owner_id": "1", "roles": [{"id": "100", "name": "@everyone",
                                                            "permissions": str(VIEW_CHANNEL)}]}
        if path == "/guilds/100/members/2":
            return {"roles": []}
        if path == "/users/@me/channels":
            return {"id": "700"}
        if method == "POST" and path.endswith("/messages"):
            posts.append((path, body["content"]))
            return {"id": "9"}
        raise AssertionError(path)

    return PrivatePoster(fetch, "500", "1"), posts


def test_the_summary_is_the_opening_lines_without_links():
    assert summary_of(REPORT) == (
        "Powerwall 3 stores more per unit; the IQ 5P is modular and smaller. Both qualify for the federal credit."
    )


def test_research_posts_the_report_in_abogis_channel_in_pieces_and_saves_no_draft():
    long_report = REPORT + "\n".join(f"- finding {n} " + "detail " * 30 for n in range(40))
    model, history = Model(long_report), History()
    poster, posts = discord()
    tool = ResearchSkill(model, "m", poster, history).tool()
    result = anyio.run(tool.run, {"question": "Powerwall 3 or IQ 5P?"})
    assert model.requests[0]["tools"] == [{"type": "web_search"}]
    assert model.requests[0]["reasoning"] == {"effort": "low"}
    assert result.startswith("Summary: Powerwall 3 stores more")
    assert "posted in Abogi's channel" in result and "draft" not in result
    assert len(posts) > 1 and all(path == "/channels/500/messages" and len(text) <= 2000 for path, text in posts)
    assert posts[0][1].startswith("**Research: Powerwall 3 or IQ 5P?**")
    assert history.entries == [('Post the research report on "Powerwall 3 or IQ 5P?" in Abogi\'s channel.', True)]
    assert not tool.outward


def test_while_the_channel_is_not_private_the_report_goes_to_the_owners_dms():
    poster, posts = discord(private=False)
    history = History()
    result = anyio.run(ResearchSkill(Model(REPORT), "m", poster, history).tool().run, {"question": "q"})
    assert "posted in the owner's direct messages" in result
    assert {path for path, _ in posts} == {"/channels/700/messages"}
    assert history.entries == []


def test_with_nothing_configured_the_report_could_not_be_posted():
    result = anyio.run(ResearchSkill(Model(REPORT), "m").tool().run, {"question": "q"})
    assert result.startswith("Summary:") and "could not be posted" in result


def test_web_search_is_on_unless_turned_off():
    assert hosted_tools({}) == [{"type": "web_search"}]
    assert hosted_tools({"ABOGI_WEB_SEARCH": "off"}) == []


async def test_platform_tools_are_offered_next_to_function_tools():
    class Fake:
        def __init__(self):
            self.requests = []
            self.responses = self

        async def create(self, **request):
            self.requests.append(json.loads(json.dumps(request)))
            return SimpleNamespace(output=[], output_text="Python 3.15.2, per python.org.")

    model = Fake()
    await run_turn(model, "m", "i", [], [], hosted_tools=[{"type": "web_search"}])
    assert model.requests[0]["tools"] == [{"type": "web_search"}]
