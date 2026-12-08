"""Claude on Microsoft Foundry, behind the Responses-API shape the loop speaks.

The core loop and the research skill call `client.responses.create(...)` with
Responses-API input items and read Responses-shaped output. `ClaudeClient`
turns each request into an Anthropic Messages request and each answer back
into output items, so the loop, approvals (ADR 0004) and the spoken stream
work unchanged on either model family.

Mapping, request side:
- `instructions` -> `system`; `input` items -> `messages`, consecutive items
  of one side merged into one message, in order.
- `function_call` items -> `tool_use` blocks; `function_call_output` ->
  `tool_result` blocks. Claude's own blocks (thinking, server tool use, web
  search results) come back as `claude_block` items and are replayed as they
  were, which Claude needs within a turn.
- Function tools -> `input_schema` tools; the platform's `{"type": "web_search"}`
  -> Claude's web search (the basic version Foundry offers on Azure).
- `reasoning.effort` -> `output_config.effort`; thinking stays adaptive (the
  model's default; it cannot be turned off on Claude Sonnet 5.5).

Answer side: text deltas stream as `response.output_text.delta` events, then a
`response.completed` event carries the finished response.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

MAX_TOKENS = 16000  # thinking counts toward it; answers here are short
WEB_SEARCH = {"type": "web_search_20250305", "name": "web_search", "max_uses": 5}
EFFORTS = {"minimal": "low", "low": "low", "medium": "medium", "high": "high"}
REFUSED = "I can't help with that one."
CACHE = {"type": "ephemeral"}


class Item(SimpleNamespace):
    """One output item; `model_dump` gives the input item the loop stores."""

    def model_dump(self, exclude_none: bool = True) -> dict[str, Any]:
        return {key: value for key, value in vars(self).items() if not (exclude_none and value is None)}


def to_messages(items: list[dict[str, Any]] | str) -> list[dict[str, Any]]:
    """Responses-API input items as Anthropic messages, one message per run of a side."""
    if isinstance(items, str):
        items = [{"role": "user", "content": items}]
    messages: list[dict[str, Any]] = []

    def add(role: str, block: dict[str, Any]) -> None:
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"].append(block)
        else:
            messages.append({"role": role, "content": [block]})

    for item in items:
        kind = item.get("type") or "message"
        if kind == "function_call":
            add("assistant", {
                "type": "tool_use",
                "id": item["call_id"],
                "name": item["name"],
                "input": _arguments(item.get("arguments")),
            })
        elif kind == "function_call_output":
            add("user", {"type": "tool_result", "tool_use_id": item["call_id"], "content": str(item.get("output", ""))})
        elif kind == "claude_block":
            add("assistant", item["block"])
        elif kind == "message" and item.get("role") in ("user", "assistant"):
            text = _text_of(item.get("content"))
            if text:
                add(item["role"], {"type": "text", "text": text})
        # Anything else (another model's reasoning or search items) has no Claude form: dropped.
    return messages


def to_tools(tools: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Responses-API tool schemas as Claude tools; the last one carries the cache breakpoint."""
    out: list[dict[str, Any]] = []
    for tool in tools or []:
        if tool.get("type") == "function":
            out.append({
                "name": tool["name"],
                "description": tool.get("description", ""),
                "input_schema": tool.get("parameters") or {"type": "object", "properties": {}},
            })
        elif tool.get("type") == "web_search":
            out.append(dict(WEB_SEARCH))
    if out:  # tools render first, so the whole tool list is cached across turns
        out[-1] = {**out[-1], "cache_control": CACHE}
    return out


def to_output(content: list[Any], refused: bool = False) -> list[Item]:
    """Claude's content blocks as Responses-API output items, in order."""
    output: list[Item] = []
    for block in content:
        kind = getattr(block, "type", "")
        if kind == "text":
            if block.text:
                output.append(Item(
                    type="message", role="assistant", content=[{"type": "output_text", "text": block.text}]
                ))
        elif kind == "tool_use":
            output.append(Item(
                type="function_call", call_id=block.id, name=block.name, arguments=json.dumps(block.input)
            ))
        else:  # thinking, redacted thinking, server tool use and results: replayed unchanged
            output.append(Item(type="claude_block", block=_plain(block)))
    if refused:
        output.append(Item(type="message", role="assistant", content=[{"type": "output_text", "text": REFUSED}]))
    return output


def output_text(output: list[Item]) -> str:
    return "".join(
        part["text"] for item in output if item.type == "message" for part in item.content
    )


class _Responses:
    def __init__(self, messages_api: Any) -> None:
        self._messages = messages_api

    async def create(
        self,
        *,
        model: str,
        input: list[dict[str, Any]] | str,
        instructions: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        reasoning: dict[str, Any] | None = None,
        stream: bool = False,
        **_ignored: Any,
    ) -> Any:
        request: dict[str, Any] = {
            "model": model,
            "max_tokens": MAX_TOKENS,
            "messages": to_messages(input),
            "cache_control": CACHE,  # automatic: caches up to the latest message within a turn
        }
        if instructions:
            request["system"] = instructions
        claude_tools = to_tools(tools)
        if claude_tools:
            request["tools"] = claude_tools
        effort = EFFORTS.get(str((reasoning or {}).get("effort") or "").lower())
        if effort:
            request["output_config"] = {"effort": effort}
        events = self._events(request)
        if stream:
            return events
        final = None
        async for event in events:
            if event.type == "response.completed":
                final = event.response
        return final

    async def _events(self, request: dict[str, Any]) -> AsyncIterator[Any]:
        """Stream one answer, continuing it while the server pauses a long tool turn."""
        content: list[Any] = []
        messages = list(request["messages"])
        while True:
            async with self._messages.stream(**{**request, "messages": messages}) as stream:
                async for event in stream:
                    if getattr(event, "type", "") == "text" and getattr(event, "text", ""):
                        yield SimpleNamespace(type="response.output_text.delta", delta=event.text)
                message = await stream.get_final_message()
            content.extend(message.content)
            if message.stop_reason != "pause_turn":
                break
            # A server tool (web search) ran long: send the turn back so it carries on.
            messages = [*request["messages"], {"role": "assistant", "content": [_plain(b) for b in content]}]
        refused = message.stop_reason == "refusal"
        if refused:
            yield SimpleNamespace(type="response.output_text.delta", delta=REFUSED)
        output = to_output(content, refused)
        response = SimpleNamespace(output=output, output_text=output_text(output), stop_reason=message.stop_reason)
        yield SimpleNamespace(type="response.completed", response=response)


class ClaudeClient:
    """An async client with `responses.create`, backed by Claude's Messages API."""

    def __init__(self, anthropic_client: Any) -> None:
        self.responses = _Responses(anthropic_client.messages)


def _arguments(raw: Any) -> Any:
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw or "{}")
    except ValueError:
        return {}


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(
        part.get("text") or ""
        for part in content or []
        if isinstance(part, dict) and part.get("type") in ("input_text", "output_text", "text") and part.get("text")
    )


def _plain(block: Any) -> dict[str, Any]:
    """A content block as the dict the API takes back."""
    if isinstance(block, dict):
        return block
    return block.model_dump(exclude_none=True)
