"""Steps only the owner can see run without approval (ADR 0005)."""

import json
from types import SimpleNamespace

import anyio
from azure.ai.agentserver.responses import InMemoryResponseProvider
from starlette.testclient import TestClient

from abogi.connectors.discord import (
    ADMINISTRATOR,
    CHANNEL,
    DIRECT,
    VIEW_CHANNEL,
    DiscordConnector,
    PrivatePoster,
    channel_privacy,
)
from abogi.core.loop import Tool, run_turn
from abogi.hosting.app import create_app
from abogi.profile import FileStore, Memory


class Item(SimpleNamespace):
    def model_dump(self, exclude_none=True):
        return dict(vars(self))


def text(content):
    return SimpleNamespace(output=[Item(type="message", role="assistant", content=content)], output_text=content)


def call(name, arguments="{}"):
    return SimpleNamespace(
        output=[Item(type="function_call", call_id="c1", name=name, arguments=arguments)], output_text=""
    )


class FakeModel:
    def __init__(self, *script):
        self.script = list(script)
        self.requests = []
        self.responses = self

    async def create(self, **request):
        self.requests.append(json.loads(json.dumps(request)))
        return self.script.pop(0) if len(self.script) > 1 else self.script[0]


def post_tool(ran, check):
    async def post(arguments):
        ran.append(arguments["text"])
        return "Posted."

    return Tool(
        "post", "Post.", {"type": "object", "properties": {}}, post,
        outward=True, read_back=lambda a: f'Post "{a["text"]}".', is_outward=check,
    )


# --- the core: a check on arguments ------------------------------------------------


async def test_a_call_whose_check_says_private_runs_at_once_and_is_reported():
    ran, held, alone = [], [], []

    async def private(arguments):  # a coroutine check
        return False

    model = FakeModel(call("post", '{"text": "hi"}'), text("Done."))
    await run_turn(
        model, "m", "i", [], [post_tool(ran, private)],
        hold=lambda c, r: held.append(r), ran_alone=lambda r, o: alone.append((r, o)),
    )
    assert ran == ["hi"] and held == []
    assert alone == [('Post "hi".', "Posted.")]


async def test_a_call_whose_check_says_outward_is_held_as_before():
    ran, held, alone = [], [], []
    model = FakeModel(call("post", '{"text": "hi"}'), text("Say Abogi, approve."))
    await run_turn(
        model, "m", "i", [], [post_tool(ran, lambda a: True)],
        hold=lambda c, r: held.append(r), ran_alone=lambda r, o: alone.append(r),
    )
    assert ran == [] and held == ['Post "hi".'] and alone == []


async def test_a_check_that_fails_counts_as_outward():
    ran, held = [], []

    def broken(arguments):
        raise RuntimeError("Discord is down")

    model = FakeModel(call("post", '{"text": "hi"}'), text("Say Abogi, approve."))
    await run_turn(model, "m", "i", [], [post_tool(ran, broken)], hold=lambda c, r: held.append(r))
    assert ran == [] and held == ['Post "hi".']


def test_a_step_that_ran_alone_is_written_to_the_history(tmp_path):
    memory = Memory(FileStore(tmp_path))
    ran = []
    model = FakeModel(call("post", '{"text": "hi"}'), text("Posted it."))

    async def tools():
        return [post_tool(ran, lambda a: False)]

    app = create_app(client_factory=lambda: model, model="m", tools_provider=tools, store=InMemoryResponseProvider(),
                     skills_provider=lambda c, m: [], hosted_tools=[], memory=memory)
    with TestClient(app) as client:
        client.post("/responses", json={"model": "x", "input": "Put hi in my channel."})
    assert ran == ["hi"]
    assert '(ran alone): Post "hi". -> Posted.' in anyio.run(memory.recent, 5)


# --- the privacy check ---------------------------------------------------------------

SERVER, OWNER, BOT, BOT_ROLE, MEMBERS, FRIEND = "100", "1", "2", "300", "301", "3"


def guild(*roles, owner=OWNER):
    everyone = {"id": SERVER, "name": "@everyone", "permissions": str(VIEW_CHANNEL)}
    bot = {"id": BOT_ROLE, "name": "Abogi", "permissions": str(VIEW_CHANNEL | ADMINISTRATOR)}
    members = {"id": MEMBERS, "name": "Members", "permissions": str(VIEW_CHANNEL)}
    return {"id": SERVER, "owner_id": owner, "roles": [everyone, bot, members, *roles]}


def channel(*overwrites):
    hidden = {"id": SERVER, "type": 0, "allow": "0", "deny": str(VIEW_CHANNEL)}
    return {"id": "500", "guild_id": SERVER, "permission_overwrites": [hidden, *overwrites]}


def check(g, c):
    return channel_privacy(g, c, OWNER, BOT, [BOT_ROLE])


def allow(who, kind=0):
    return {"id": who, "type": kind, "allow": str(VIEW_CHANNEL), "deny": "0"}


def test_a_channel_hidden_from_everyone_but_the_bot_is_private():
    assert check(guild(), channel()).private
    assert check(guild(), channel(allow(BOT_ROLE))).private  # the bot's own role may see it
    assert check(guild(), channel(allow(BOT, kind=1), allow(OWNER, kind=1))).private


def test_everyone_able_to_read_it_is_not_private():
    open_channel = {"id": "500", "guild_id": SERVER, "permission_overwrites": []}
    privacy = check(guild(), open_channel)
    assert not privacy.private and privacy.reason == "everyone in the server can read it"


def test_another_role_or_member_allowed_in_is_not_private():
    assert check(guild(), channel(allow(MEMBERS))).reason == 'the role "Members" can read it'
    assert check(guild(), channel(allow(FRIEND, kind=1))).reason == "another member can read it"


def test_an_administrator_role_is_not_private():
    mods = {"id": "302", "name": "Mods", "permissions": str(ADMINISTRATOR)}
    assert check(guild(mods), channel()).reason == 'the role "Mods" is an administrator'


def test_a_server_the_owner_does_not_own_is_not_private():
    assert check(guild(owner=FRIEND), channel()).reason == "the owner is not the server's owner"


# --- post_to_discord and the private poster ---------------------------------------------


def fake_discord(private=True):
    calls = []

    async def fetch(path, params, *, method="GET", body=None):
        calls.append((method, path, body))
        if path == "/users/@me/guilds":
            return [{"id": SERVER, "name": "Studio"}]
        if path == f"/guilds/{SERVER}/channels":
            return [{"id": "500", "name": "abogi", "type": 0}, {"id": "11", "name": "general", "type": 0}]
        if path == "/users/@me":
            return {"id": BOT}
        if path == "/channels/500":
            return channel() if private else channel(allow(MEMBERS))
        if path == f"/guilds/{SERVER}":
            return guild()
        if path == f"/guilds/{SERVER}/members/{BOT}":
            return {"roles": [BOT_ROLE]}
        if path == "/users/@me/channels":
            return {"id": "700"}
        if path.endswith("/messages") and method == "POST":
            return {"id": "1"}
        raise AssertionError((method, path))

    return fetch, calls


def post_check(private):
    fetch, _ = fake_discord(private)
    connector = DiscordConnector(fetch, [SERVER], own_channel="500", owner_id=OWNER)
    tool = next(t for t in anyio.run(connector.tools) if t.name == "post_to_discord")
    return lambda arguments: anyio.run(tool.outward_call, arguments)


def test_a_post_runs_alone_only_in_abogis_channel_while_it_is_private():
    assert post_check(True)({"channel": "abogi", "text": "hi"}) is False
    assert post_check(True)({"channel": "general", "text": "hi"}) is True
    assert post_check(False)({"channel": "abogi", "text": "hi"}) is True


def test_without_abogis_channel_configured_every_post_is_held():
    fetch, _ = fake_discord()
    tool = next(t for t in anyio.run(DiscordConnector(fetch, [SERVER]).tools) if t.name == "post_to_discord")
    assert anyio.run(tool.outward_call, {"channel": "abogi", "text": "hi"}) is True


def posts(calls):
    return [(path, body["content"]) for method, path, body in calls if method == "POST" and path.endswith("/messages")]


def test_the_poster_uses_the_channel_while_private_and_otherwise_the_owners_dms_with_one_note():
    fetch, calls = fake_discord(private=False)
    poster = PrivatePoster(fetch, "500", OWNER)
    assert anyio.run(poster.deliver, "Alert: one") == DIRECT
    assert anyio.run(poster.deliver, "Alert: two") == DIRECT
    sent = posts(calls)
    assert [path for path, _ in sent] == ["/channels/700/messages"] * 3
    assert 'the role "Members" can read it' in sent[0][1]
    assert [content for _, content in sent[1:]] == ["Alert: one", "Alert: two"]


def test_the_poster_goes_back_to_the_channel_once_it_is_private_again():
    state = {"private": False}
    calls = []

    async def fetch(path, params, *, method="GET", body=None):
        inner, seen = fake_discord(state["private"])
        result = await inner(path, params, method=method, body=body)
        calls.extend(seen)
        return result

    poster = PrivatePoster(fetch, "500", OWNER)
    anyio.run(poster.deliver, "first")
    state["private"] = True
    assert anyio.run(poster.deliver, "second") == CHANNEL
    state["private"] = False
    anyio.run(poster.deliver, "third")
    notes = [c for p, c in posts(calls) if "not private" in c]
    assert len(notes) == 2  # told again after it had been private
    assert ("/channels/500/messages", "second") in posts(calls)


def test_a_long_post_is_split_into_discord_sized_pieces():
    fetch, calls = fake_discord()
    anyio.run(PrivatePoster(fetch, "500", OWNER).deliver, "word " * 900)
    pieces = posts(calls)
    assert len(pieces) == 3 and all(len(c) <= 2000 for _, c in pieces)
