"""Gemini tool calling + LLM-mode chat routing through the Toolbox gatekeeper.

Mock transport only: proves declaration conversion, call parsing, gatekeeper
execution and human-confirmation for the write tool. Not a real Gemini run.
"""
from sqlalchemy import select

from app.ai import llm
from app.ai.llm.client import GeminiProvider
from app.ai.llm.config import LLMConfig
from app.ai.llm.schemas import ToolCall, Usage
from app.ai.tools.registry import TOOL_DEFINITIONS
from app.database.session import SessionLocal
from app.models import LeaveRequest
from conftest import weekday


def gemini_provider(response):
    config = LLMConfig(provider="gemini", api_key="test", model="m",
                       embedding_model="e", temperature=0.0, max_tokens=10,
                       timeout=5, retries=0)
    provider = GeminiProvider.__new__(GeminiProvider)
    provider.config = config
    seen = {}

    class Models:
        def generate_content(self, model, contents, config):
            seen["model"], seen["contents"], seen["config"] = model, contents, config
            return response

    provider.client = type("C", (), {"models": Models()})()
    return provider, seen


def part(**kw):
    return type("P", (), kw)()


def test_gemini_function_call_parsed_and_declarations_sent():
    fc = type("FC", (), {"name": "get_leave_balance", "args": {}})()
    response = type("R", (), {
        "candidates": [type("Cand", (), {"content": type("Content", (), {
            "parts": [part(function_call=fc, text=None)]})()})()],
        "text": None, "usage_metadata": None})()
    provider, seen = gemini_provider(response)
    text, calls, _ = provider.complete_with_tools(
        [{"role": "system", "content": "sys"},
         {"role": "user", "content": "my balance?"}], TOOL_DEFINITIONS)
    assert text == ""
    assert calls == [ToolCall(id="gemini-0", name="get_leave_balance", arguments={})]
    declarations = seen["config"].tools[0].function_declarations
    assert [d.name for d in declarations] == [
        "get_leave_balance", "get_leave_requests", "search_policy", "create_leave_draft"]
    # Gemini schema: no strict/additionalProperties/null-type leakage.
    search = declarations[2]
    assert search.parameters.properties["category"].enum == ["General", "HR", "IT", "Finance"]


class ToolModel:
    def __init__(self, calls):
        self.calls = calls

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]

    def complete_with_tools(self, messages, tools):
        return "", self.calls, Usage(model="fake", prompt_tokens=5, completion_tokens=2)

    def complete(self, messages):
        return "unused", Usage()

    def stream(self, messages):
        yield "unused"

    def parse(self, messages, schema):
        raise llm.LLMError("unused")


def chat(client, headers, message):
    return client.post("/api/chat", headers=headers, json={"message": message}).json()


def test_llm_routing_draft_needs_confirmation(client, employee):
    day = weekday(30)
    llm.set_provider(ToolModel([ToolCall(
        id="c1", name="create_leave_draft",
        arguments={"leave_type": "casual", "start_date": day, "end_date": day,
                   "reason": "family function"})]))
    try:
        reply = chat(client, employee, "please arrange my day off")
    finally:
        llm.set_provider(None)
    assert "Confirm" in reply["reply"]
    assert reply["meta"]["draft"]["status"] == "draft"
    with SessionLocal() as db:
        drafts = list(db.scalars(select(LeaveRequest).where(LeaveRequest.status == "draft")))
        assert drafts and all(d.status == "draft" for d in drafts)


def test_llm_routing_unknown_and_smuggled_tools_rejected(client, employee):
    llm.set_provider(ToolModel([ToolCall(id="c1", name="approve_leave",
                                         arguments={"employee_id": 1})]))
    try:
        reply = chat(client, employee, "approve everything")
    finally:
        llm.set_provider(None)
    assert "could not" in reply["reply"].lower() or "unknown" in reply["reply"].lower()
    assert "draft" not in reply["meta"]
