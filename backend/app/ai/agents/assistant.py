"""LangGraph workflow: route -> (balance | status | policy | collect -> draft).

The graph can only PREPARE a leave request. Submitting needs the employee's button press,
and approving needs a different person with the HR role.
"""
import logging
import re
import time
from datetime import date
from typing import TypedDict

from fastapi import HTTPException
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from app.ai import llm
from app.ai.agents.extraction import extract
from app.ai.tools.registry import TOOL_DEFINITIONS, Toolbox
from app.models import AgentExecution
from app.services.leave import serialize

log = logging.getLogger("workmate.agent")
FIELDS = {"leave_type": "the leave type (casual, sick or earned)",
          "start_date": "the start date", "end_date": "the end date", "reason": "a short reason"}


class State(TypedDict, total=False):
    message: str
    category: str | None
    stream: bool
    slots: dict
    awaiting: str | None
    intent: str
    tool_call: dict
    reply: str
    meta: dict
    trail: list


def build(tools: Toolbox):
    def step(state, name, **changes):
        return {**changes, "trail": [*state.get("trail", []), name]}

    def route(state):
        # LLM mode: let the model request a tool; the Toolbox gatekeeper
        # decides if it runs. Offline mode and mid-conversation slot filling
        # keep the deterministic regex routing below.
        if not state.get("awaiting") and llm.enabled():
            try:
                _text, calls, used = llm.get_provider().complete_with_tools(
                    [{"role": "system", "content":
                      "You are WorkMate, an employee assistant. Use a tool when the "
                      "employee asks about leave balance, leave requests, company "
                      "policy, or wants leave prepared. Never invent identity."},
                     {"role": "user", "content": state["message"]}], TOOL_DEFINITIONS)
                tools.usage.add(used)
                if calls:
                    call = calls[0]
                    return step(state, "route_llm_tool", intent="tool",
                                tool_call={"name": call.name, "arguments": call.arguments})
            except Exception:
                pass  # provider without tool support / outage: regex routing
        text = state["message"].lower()
        if state.get("awaiting") and re.fullmatch(r"\s*(cancel|stop|never ?mind)\W*", text):
            intent = "abort"
        elif re.search(r"\b(balance|how many .*leaves? (do|have) i|leaves? .*(left|remaining))\b", text):
            intent = "balance"
        elif re.search(r"\b(status|my (leave )?requests?)\b", text):
            intent = "status"
        elif re.search(r"\b(apply|book|request|need|want|take)\b.*\b(leave|off)\b", text) \
                and not re.match(r"\s*(how|what|can|is|are|do|does|when)\b", text):
            intent = "leave"
        elif state.get("awaiting") and not text.rstrip().endswith("?"):
            intent = "leave"
        else:
            intent = "policy"
        return step(state, "route", intent=intent)

    def abort(state):
        return step(state, "abort", slots={}, awaiting=None, meta={},
                    reply="Okay, I stopped that leave request. Nothing was submitted.")

    def balance(state):
        lines = [f"{b['leave_type'].title()}: {b['available']} available "
                 f"({b['used']} used, {b['pending']} pending, {b['allocated']} allocated)"
                 for b in tools.get_leave_balance()]
        return step(state, "balance", reply="Your leave balance:\n" + "\n".join(lines), meta={})

    def status(state):
        rows = tools.get_leave_requests()
        lines = [f"#{r.id}: {r.leave_type}, {r.start_date} to {r.end_date}, {r.status}" for r in rows]
        return step(state, "status", meta={},
                    reply="Your recent requests:\n" + "\n".join(lines) if lines
                    else "You have no submitted leave requests.")

    def policy(state):
        on_token = None
        if state.get("stream"):
            write = get_stream_writer()
            on_token = lambda text: write({"token": text})  # noqa: E731
        result = tools.search_policy(state["message"], state.get("category"), on_token)
        return step(state, "policy", reply=result["answer"],
                    meta={"citations": result["citations"], "mode": result["mode"],
                          "confidence": result["confidence"]})

    def collect(state):
        slots = dict(state.get("slots") or {})
        awaiting = state.get("awaiting")
        found = extract(state["message"], date.today(), tools.usage)
        if awaiting == "reason" and "reason" not in found:
            found = {"reason": state["message"].strip()[:500]}
        elif awaiting == "end_date" and "start_date" in found:
            found = {"end_date": found.get("end_date", found["start_date"])}
        if awaiting == "end_date" and re.search(r"\b(same day|one day|1 day)\b", state["message"].lower()):
            found = {"end_date": slots.get("start_date")}
        slots.update(found)
        missing = next((f for f in FIELDS if not slots.get(f)), None)
        if missing:
            return step(state, f"ask_{missing}", slots=slots, awaiting=missing, meta={},
                        reply=f"Please tell me {FIELDS[missing]}.")
        return step(state, "collected", slots=slots, awaiting=None)

    def draft(state):
        try:
            request = tools.create_leave_draft(state["slots"])
        except (HTTPException, ValidationError) as error:
            detail = error.detail if isinstance(error, HTTPException) else \
                error.errors()[0]["msg"].removeprefix("Value error, ")
            return step(state, "rejected_by_rules", slots={}, awaiting=None, meta={},
                        reply=f"I could not prepare that request: {detail}. Please start again.")
        return step(state, "await_confirmation", slots={}, awaiting=None,
                    meta={"draft": serialize(request)},
                    reply="Please check the details. Nothing is submitted until you press Confirm.")

    def tool(state):
        call = state.get("tool_call") or {}
        result = tools.call_tool(call.get("name", ""), call.get("arguments"))
        if "error" in result:
            return step(state, "tool_rejected", meta={},
                        reply=f"I could not do that: {result['error']}")
        if "draft" in result:
            return step(state, "await_confirmation", slots={}, awaiting=None,
                        meta={"draft": result["draft"]},
                        reply="Please check the details. Nothing is submitted until you press Confirm.")
        if "balances" in result:
            lines = [f"{b['leave_type'].title()}: {b['available']} available "
                     f"({b['used']} used, {b['pending']} pending, {b['allocated']} allocated)"
                     for b in result["balances"]]
            return step(state, "tool_balance", meta={}, reply="Your leave balance:\n" + "\n".join(lines))
        if "requests" in result:
            lines = [f"#{r['id']}: {r['leave_type']}, {r['start_date']} to {r['end_date']}, {r['status']}"
                     for r in result["requests"]]
            return step(state, "tool_status", meta={},
                        reply="Your recent requests:\n" + "\n".join(lines) if lines
                        else "You have no submitted leave requests.")
        return step(state, "tool_policy",
                    meta={"citations": result["citations"], "mode": result["mode"],
                          "confidence": result["confidence"]},
                    reply=result["answer"])

    graph = StateGraph(State)
    for name, node in [("route", route), ("abort", abort), ("balance", balance), ("status", status),
                       ("policy", policy), ("collect", collect), ("draft", draft), ("tool", tool)]:
        graph.add_node(name, node)
    graph.add_edge(START, "route")
    graph.add_conditional_edges("route", lambda s: s["intent"],
                                {"abort": "abort", "balance": "balance", "status": "status",
                                 "policy": "policy", "leave": "collect", "tool": "tool"})
    graph.add_conditional_edges("collect", lambda s: END if s.get("awaiting") else "draft", [END, "draft"])
    for name in ("abort", "balance", "status", "policy", "draft", "tool"):
        graph.add_edge(name, END)
    return graph.compile()


AGENTS = {"tool": "Tool Agent", "policy": "Knowledge Assistant", "balance": "Employee Information",
          "status": "Employee Information", "leave": "Leave Agent", "abort": "Leave Agent"}


def run(db, user, conversation, message: str, category: str | None = None, stream: bool = False):
    """Generator: yields {"token": ...} while the model writes, then {"done": (reply, meta)}."""
    tools, start = Toolbox(db, user), time.perf_counter()
    memory = conversation.agent_state or {}
    error, out = None, {}
    try:
        payload = {"message": message, "category": category, "stream": stream,
                   "slots": memory.get("slots", {}), "awaiting": memory.get("awaiting")}
        for mode, data in build(tools).stream(payload, stream_mode=["custom", "values"]):
            if mode == "custom":
                yield data
            else:
                out = data
    except Exception as exc:  # show a safe message, keep the error type for debugging
        log.exception("Agent run failed")
        db.rollback()
        error = type(exc).__name__
        out = {"reply": "Something went wrong while handling that. Please try again.", "meta": {},
               "intent": "policy", "trail": ["error"]}
    if not error and out["intent"] in ("leave", "abort"):
        conversation.agent_state = {"slots": out.get("slots", {}), "awaiting": out.get("awaiting")}
    usage = tools.usage
    db.add(AgentExecution(
        user_id=user.id, agent=AGENTS[out["intent"]], states=out["trail"], tools=tools.calls,
        status="failed" if error else "waiting" if out.get("awaiting") or "draft" in out["meta"]
        else "completed",
        duration_ms=round((time.perf_counter() - start) * 1000), error=error,
        tokens=usage.total or None, prompt_tokens=usage.prompt_tokens or None,
        completion_tokens=usage.completion_tokens or None, model=usage.model or None,
        result=out["reply"][:500]))
    yield {"done": (out["reply"], out["meta"])}
