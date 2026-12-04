"""The Discord relay: owner-only DMs, one conversation per channel, alerts once."""

import json
from types import SimpleNamespace

from abogi.channels.discord import Relay, split_message, without_tag
from abogi.skills.alerts import ALERT_CHECK

OWNER = 42


class Agent:
    def __init__(self, answers):
        self.answers = list(answers)
        self.requests = []
        self.responses = self

    def create(self, **request):
        self.requests.append(request)
        n = len(self.requests)
        return SimpleNamespace(id=f"resp_{n}", output_text=self.answers.pop(0))


def test_only_the_owners_direct_messages_are_answered():
    relay = Relay(Agent([]), OWNER)
    assert relay.accepts(OWNER, is_dm=True, is_bot=False)
    assert not relay.accepts(7, is_dm=True, is_bot=False)  # someone else
    assert not relay.accepts(OWNER, is_dm=False, is_bot=False)  # in a server channel
    assert not relay.accepts(OWNER, is_dm=True, is_bot=True)


def test_in_a_server_channel_only_the_owners_tag_is_answered():
    relay = Relay(Agent([]), OWNER)
    assert relay.accepts(OWNER, is_dm=False, is_bot=False, tagged=True)
    assert not relay.accepts(OWNER, is_dm=False, is_bot=False, tagged=False)  # ordinary channel chatter
    assert not relay.accepts(7, is_dm=False, is_bot=False, tagged=True)  # someone else tagging the bot
    assert not relay.accepts(OWNER, is_dm=False, is_bot=True, tagged=True)  # another bot
    assert without_tag("<@99> what is on today?", 99) == "what is on today?"
    assert without_tag("<@!99> Abogi, approve", 99) == "Abogi, approve"
    assert without_tag("ask <@7> instead", 99) == "ask <@7> instead"  # someone else's tag stays


async def test_each_channel_is_one_conversation_so_approvals_follow_the_read_back():
    agent = Agent(["Send it to Sam? Say Abogi, approve.", "Sent."])
    relay = Relay(agent, OWNER)
    await relay.answer(1, "Email Sam that I am late.")
    assert await relay.answer(1, "Abogi, approve") == "Sent."
    assert "previous_response_id" not in agent.requests[0]
    assert agent.requests[1]["previous_response_id"] == "resp_1"


async def test_the_alert_check_is_a_plain_request_answered_by_code():
    alert = {"alerts": [{"id": "event:e1", "text": "A meeting starts at 2:00 PM, in 8 minutes."}]}
    agent = Agent([json.dumps(alert)])
    assert await Relay(agent, OWNER).alerts() == alert["alerts"]
    assert agent.requests[0] == {"input": ALERT_CHECK}


async def test_a_reply_under_the_briefing_continues_its_conversation(tmp_path):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from abogi.channels.discord import build_unasked
    from abogi.channels.proactive import BRIEFING_PROMPT

    class Poster:
        async def deliver(self, text):
            return "the owner's direct messages"

    agent = Agent(["Two meetings today.", "The second is with Sam at 3 PM.", '{"alerts": []}'])
    relay = Relay(agent, OWNER, own_channel=500)
    env = {"ABOGI_OUTBOX": str(tmp_path / "outbox.jsonl"), "ABOGI_PROFILE_DIR": str(tmp_path / "profile")}
    unasked = build_unasked(env, relay, Poster(), 500)
    await unasked.step(datetime(2026, 12, 4, 7, 0, tzinfo=ZoneInfo("UTC")))
    await relay.answer(500, "Tell me more about the second meeting.")
    assert agent.requests[0] == {"input": BRIEFING_PROMPT}
    assert agent.requests[2]["previous_response_id"] == "resp_1"  # after the alert check in between


def test_in_abogis_channel_the_owner_need_not_tag_the_bot():
    relay = Relay(Agent([]), OWNER, own_channel=500)
    assert relay.accepts(OWNER, is_dm=False, is_bot=False, channel_id=500)
    assert not relay.accepts(OWNER, is_dm=False, is_bot=False, channel_id=11)  # another channel still needs a tag
    assert not relay.accepts(7, is_dm=False, is_bot=False, channel_id=500)  # someone else
    assert not Relay(Agent([]), OWNER).accepts(OWNER, is_dm=False, is_bot=False, channel_id=500)  # not configured


def test_long_replies_are_split_at_line_breaks_under_the_limit():
    text = ("line " * 30 + "\n") * 30
    pieces = split_message(text, limit=500)
    assert all(len(p) <= 500 for p in pieces)
    assert "".join(p.replace("\n", "") for p in pieces).replace(" ", "") == text.replace("\n", "").replace(" ", "")
    assert split_message("") == ["(no answer)"]
