"""Claude behind the Responses-API shape: request mapping, the loop end to end, no network."""

import json
from types import SimpleNamespace

from abogi.core.loop import Tool, stream_turn
from abogi.hosting import backend
from abogi.hosting.claude import REFUSED, ClaudeClient, to_messages, to_tools


class Block(SimpleNamespace):
    def model_dump(self, exclude_none=True):
        return {k: v for k, v in vars(self).items() if v is not None}


def text(t):
    return Block(type="text", text=t)


def tool_use(name, arguments, id="tu_1"):
    return Block(type="tool_use", id=id, name=name, input=arguments)


def thinking():
    return Block(type="thinking", thinking="", signature="sig")


class Stream:
    def __init__(self, content, stop_reason):
        self.content, self.stop_reason = content, stop_reason

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __aiter__(self):
        return self._events()

    async def _events(self):
        for block in self.content:
            if block.type == "text":
                yield SimpleNamespace(type="text", text=block.text, snapshot="")

    async def get_final_message(self):
        return SimpleNamespace(content=self.content, stop_reason=self.stop_reason)


class FakeMessages:
    """Scripted Claude answers; records every request."""

    def __init__(self, *script):
        self.script = list(script)
        self.requests = []

    def stream(self, **request):
        self.requests.append(json.loads(json.dumps(request)))
        content, stop_reason = self.script.pop(0)
        return Stream(content, stop_reason)


def claude(*script):
    messages = FakeMessages(*script)
    return ClaudeClient(SimpleNamespace(messages=messages)), messages


def test_items_become_messages_one_per_side_in_order():
    items = [
        {"role": "user", "content": "Anything today?"},
        {"type": "claude_block", "block": {"type": "thinking", "thinking": "", "signature": "s"}},
        {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Let me check."}]},
        {"type": "function_call", "call_id": "c1", "name": "calendar", "arguments": '{"day": "today"}'},
        {"type": "function_call_output", "call_id": "c1", "output": "Dentist at 3pm."},
        {"type": "reasoning", "summary": []},  # another model's item: no Claude form
        {"role": "user", "content": "Stop using tools."},
    ]
    assert to_messages(items) == [
        {"role": "user", "content": [{"type": "text", "text": "Anything today?"}]},
        {"role": "assistant", "content": [
            {"type": "thinking", "thinking": "", "signature": "s"},
            {"type": "text", "text": "Let me check."},
            {"type": "tool_use", "id": "c1", "name": "calendar", "input": {"day": "today"}},
        ]},
        {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "c1", "content": "Dentist at 3pm."},
            {"type": "text", "text": "Stop using tools."},
        ]},
    ]


def test_function_tools_and_web_search_map_to_claude_tools_with_the_list_cached():
    tools = to_tools([
        {"type": "function", "name": "calendar", "description": "Events.", "parameters": {"type": "object"}},
        {"type": "web_search"},
    ])
    assert tools[0] == {"name": "calendar", "description": "Events.", "input_schema": {"type": "object"}}
    assert tools[1]["type"] == "web_search_20250305" and tools[1]["name"] == "web_search"
    assert tools[-1]["cache_control"] == {"type": "ephemeral"}


async def test_the_loop_runs_a_tool_on_claude_and_replays_its_turn():
    ran = []

    async def look(arguments):
        ran.append(arguments)
        return "Dentist at 3pm."

    tool = Tool("calendar", "Today's events.", {"type": "object", "properties": {}}, look)
    client, messages = claude(
        ([thinking(), text("Let me check."), tool_use("calendar", {"day": "today"})], "tool_use"),
        ([text("Dentist at three.")], "end_turn"),
    )
    items = [{"role": "user", "content": "Anything today?"}]
    said = [part async for part in stream_turn(
        client, "claude-sonnet-5-5", "You are Abogi.", items, [tool], reasoning_effort="low"
    )]

    assert "".join(said) == "Let me check. Dentist at three."
    assert ran == [{"day": "today"}]
    first, second = messages.requests
    assert first["system"] == "You are Abogi." and first["output_config"] == {"effort": "low"}
    assert first["model"] == "claude-sonnet-5-5" and "thinking" not in first  # adaptive, the default
    assistant, results = second["messages"][1], second["messages"][2]
    assert [b["type"] for b in assistant["content"]] == ["thinking", "text", "tool_use"]  # replayed unchanged
    assert results["content"][0] == {"type": "tool_result", "tool_use_id": "tu_1", "content": "Dentist at 3pm."}


async def test_a_plain_request_returns_the_report_text():
    client, messages = claude(([text("Python 3.15.2, per python.org.")], "end_turn"))
    response = await client.responses.create(
        model="claude-sonnet-5-5", instructions="Research.", input="Latest Python?", tools=[{"type": "web_search"}]
    )
    assert response.output_text == "Python 3.15.2, per python.org."
    assert messages.requests[0]["messages"] == [{"role": "user", "content": [{"type": "text", "text": "Latest Python?"}]}]


async def test_a_refusal_is_said_plainly():
    client, _ = claude(([], "refusal"))
    response = await client.responses.create(model="claude-sonnet-5-5", input="...")
    assert response.output_text == REFUSED


async def test_a_paused_turn_is_sent_back_until_it_finishes():
    search = Block(type="server_tool_use", id="s1", name="web_search", input={"query": "x"})
    client, messages = claude(([search], "pause_turn"), ([text("Found it.")], "end_turn"))
    response = await client.responses.create(model="claude-sonnet-5-5", input="Look it up.")
    assert response.output_text == "Found it."
    assert messages.requests[1]["messages"][-1] == {"role": "assistant", "content": [search.model_dump()]}


def test_a_claude_deployment_gets_the_claude_client_on_the_resources_anthropic_endpoint():
    assert backend.is_claude("claude-sonnet-5-5") and not backend.is_claude("gpt-5-mini")
    endpoint = "https://res-1.services.ai.azure.com/api/projects/abogi"
    assert backend.claude_base_url(endpoint) == "https://res-1.services.ai.azure.com/anthropic/"
    client = backend.make_client({"FOUNDRY_PROJECT_ENDPOINT": endpoint, "AZURE_AI_MODEL_DEPLOYMENT_NAME": "claude-sonnet-5-5"})
    assert isinstance(client, ClaudeClient)
