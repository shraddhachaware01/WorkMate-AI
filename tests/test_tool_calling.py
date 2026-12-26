"""Native (OpenAI) tool calling: definitions, parsing, and safe dispatch.

The SDK runs against hand-written HTTP replies; no network, no key. Dispatch
tests use the real Toolbox against the seeded test database.
"""
import json

import httpx
import pytest
from openai import OpenAI
from sqlalchemy import select

from app.ai.llm import LLMError
from app.ai.llm.client import GeminiProvider, OpenAIProvider
from app.ai.llm.config import llm_config
from app.ai.llm.schemas import ToolCall
from app.ai.tools.registry import TOOL_DEFINITIONS, Toolbox
from app.database.session import SessionLocal
from app.models import User
from conftest import weekday

NAMES = ["get_leave_balance", "get_leave_requests", "search_policy", "create_leave_draft"]


def test_definitions_are_strict_and_carry_no_identity():
    assert [t["function"]["name"] for t in TOOL_DEFINITIONS] == NAMES
    for tool in TOOL_DEFINITIONS:
        params = tool["function"]["parameters"]
        assert tool["type"] == "function" and tool["function"]["strict"] is True
        assert params["additionalProperties"] is False
        assert set(params["required"]) == set(params["properties"])
        # Identity/status must never be model-supplied arguments.
        assert not {"employee_id", "user_id", "status", "role"} & set(params["properties"])


def provider_returning(message):
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        return httpx.Response(200, json={
            "id": "1", "object": "chat.completion", "created": 0, "model": "m",
            "usage": {"prompt_tokens": 11, "completion_tokens": 4, "total_tokens": 15},
            "choices": [{"index": 0, "finish_reason": "tool_calls", "message": message}]})

    provider = OpenAIProvider.__new__(OpenAIProvider)
    provider.config = llm_config()
    provider.client = OpenAI(api_key="test",
                             http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    return provider, seen


def test_openai_tool_calls_are_parsed():
    provider, seen = provider_returning({
        "role": "assistant", "content": None,
        "tool_calls": [{"id": "call_1", "type": "function",
                        "function": {"name": "create_leave_draft",
                                     "arguments": json.dumps({
                                         "leave_type": "casual", "start_date": "2027-02-01",
                                         "end_date": "2027-02-01", "reason": "family function"})}}]})
    text, calls, usage = provider.complete_with_tools(
        [{"role": "user", "content": "book casual leave"}], TOOL_DEFINITIONS)
    assert text == "" and usage.total == 15
    assert calls == [ToolCall(id="call_1", name="create_leave_draft", arguments={
        "leave_type": "casual", "start_date": "2027-02-01",
        "end_date": "2027-02-01", "reason": "family function"})]
    assert seen["tool_choice"] == "auto"
    assert [t["function"]["name"] for t in seen["tools"]] == NAMES


def test_text_only_reply_and_bad_arguments():
    provider, _ = provider_returning({"role": "assistant", "content": "Hello"})
    text, calls, _ = provider.complete_with_tools([], TOOL_DEFINITIONS)
    assert (text, calls) == ("Hello", [])

    provider, _ = provider_returning({
        "role": "assistant", "content": None,
        "tool_calls": [{"id": "c", "type": "function",
                        "function": {"name": "get_leave_balance", "arguments": "not json"}}]})
    with pytest.raises(LLMError):
        provider.complete_with_tools([], TOOL_DEFINITIONS)


def test_gemini_tool_calling_is_honestly_unsupported():
    with pytest.raises(LLMError):
        GeminiProvider.__new__(GeminiProvider).complete_with_tools([], TOOL_DEFINITIONS)


@pytest.fixture
def toolbox():
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "employee@technova.example"))
        yield Toolbox(db, user)
        db.rollback()


def test_dispatch_read_tools(toolbox):
    balances = toolbox.call_tool("get_leave_balance", {})
    assert {b["leave_type"] for b in balances["balances"]} == {"casual", "sick", "earned"}
    assert "requests" in toolbox.call_tool("get_leave_requests", {})
    policy = toolbox.call_tool("search_policy", {
        "question": "How many days can I work from home?", "category": None})
    assert policy["citations"] and policy["mode"] in {"extractive", "llm"}
    assert [c["tool"] for c in toolbox.calls] == NAMES[:3]


def test_dispatch_creates_draft_only(toolbox):
    day = weekday(60)
    result = toolbox.call_tool("create_leave_draft", {
        "leave_type": "earned", "start_date": day, "end_date": day, "reason": "tool call test"})
    assert result["requires_confirmation"] is True
    assert result["draft"]["status"] == "draft"  # never submitted by the model


def test_dispatch_refuses_unknown_tools_and_smuggled_arguments(toolbox):
    assert "error" in toolbox.call_tool("approve_leave", {"request_id": 1})
    assert "error" in toolbox.call_tool("get_leave_balance", {"employee_id": 2})
    day = weekday(61)
    refused = toolbox.call_tool("create_leave_draft", {
        "leave_type": "earned", "start_date": day, "end_date": day,
        "reason": "smuggle test", "status": "approved"})
    assert "error" in refused and "draft" not in refused
    assert "error" in toolbox.call_tool("search_policy", {"question": "x", "category": "Secret"})


def test_execute_tool_calls_returns_tool_messages(toolbox):
    messages = toolbox.execute_tool_calls(
        [ToolCall(id="call_9", name="get_leave_balance", arguments={})])
    assert messages[0]["role"] == "tool" and messages[0]["tool_call_id"] == "call_9"
    assert "balances" in json.loads(messages[0]["content"])


def test_draft_from_tool_call_still_needs_the_confirm_button(client, employee):
    day = weekday(62)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "employee@technova.example"))
        result = Toolbox(db, user).call_tool("create_leave_draft", {
            "leave_type": "casual", "start_date": day, "end_date": day, "reason": "confirm test"})
        db.commit()
    draft_id = result["draft"]["id"]
    mine = client.get("/api/leave", headers=employee).json()["requests"]
    assert next(r for r in mine if r["id"] == draft_id)["status"] == "draft"
    confirmed = client.post(f"/api/leave/{draft_id}/confirm", headers=employee)
    assert confirmed.json()["status"] == "pending"
