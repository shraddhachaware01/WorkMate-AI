"""The only actions an agent may take. Identity comes from the login, never from the model.

TOOL_DEFINITIONS describes these actions in OpenAI's native tool-calling format.
A model may *request* a call; Toolbox.call_tool is the gatekeeper that decides
whether it runs. It accepts only the four allow-listed names, rejects any
argument the tool does not declare (so a model cannot smuggle in an
employee_id, a status, or similar), and always acts as the logged-in user.
create_leave_draft only ever creates a draft: submitting still needs the
employee's Confirm button, and approving still needs a different HR user.
"""
import json
import time

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from app.ai.llm.schemas import ToolCall, Usage
from app.ai.rag import generator
from app.models import LeaveRequest
from app.schemas import LeaveInput
from app.services import leave

CATEGORIES = ("General", "HR", "IT", "Finance")


def _tool(name, description, properties, required):
    return {"type": "function",
            "function": {"name": name, "description": description, "strict": True,
                         "parameters": {"type": "object", "properties": properties,
                                        "required": required, "additionalProperties": False}}}


TOOL_DEFINITIONS = [
    _tool("get_leave_balance",
          "Get the logged-in employee's own leave balances (allocated, used, pending, available).",
          {}, []),
    _tool("get_leave_requests",
          "List the logged-in employee's own recent submitted leave requests and their statuses.",
          {}, []),
    _tool("search_policy",
          "Search company policy documents and answer with citations. Refuses when there is no evidence.",
          {"question": {"type": "string", "description": "The policy question to answer."},
           "category": {"type": ["string", "null"], "enum": [*CATEGORIES, None],
                        "description": "Optional document category, or null for all categories."}},
          ["question", "category"]),
    _tool("create_leave_draft",
          "Prepare (but do NOT submit) a leave request draft for the logged-in employee. "
          "The employee must review it and press Confirm before anything is submitted.",
          {"leave_type": {"type": "string", "enum": ["casual", "sick", "earned"]},
           "start_date": {"type": "string", "description": "First day of leave, YYYY-MM-DD."},
           "end_date": {"type": "string", "description": "Last day of leave, YYYY-MM-DD."},
           "reason": {"type": "string", "description": "Short reason given by the employee."}},
          ["leave_type", "start_date", "end_date", "reason"]),
]

# Exactly the arguments each tool may receive. Anything else is rejected.
_ALLOWED_ARGS = {t["function"]["name"]: set(t["function"]["parameters"]["properties"])
                 for t in TOOL_DEFINITIONS}


class Toolbox:
    def __init__(self, db, user):
        self.db, self.user, self.calls, self.usage = db, user, [], Usage()

    def _run(self, name, fn):
        start, ok = time.perf_counter(), False
        try:
            result = fn()
            ok = True
            return result
        finally:
            self.calls.append({"tool": name, "ok": ok,
                               "ms": round((time.perf_counter() - start) * 1000)})

    def get_leave_balance(self):
        return self._run("get_leave_balance", lambda: leave.balances(self.db, self.user.employee.id))

    def get_leave_requests(self):
        return self._run("get_leave_requests", lambda: list(self.db.scalars(
            select(LeaveRequest).where(LeaveRequest.employee_id == self.user.employee.id,
                                       LeaveRequest.status != "draft")
            .order_by(LeaveRequest.id.desc()).limit(5))))

    def search_policy(self, question, category=None, on_token=None):
        result = self._run("search_policy", lambda: generator.answer(
            self.db, question, category, on_token))
        self.usage.add(result["usage"])
        return result

    def create_leave_draft(self, data: dict):
        return self._run("create_leave_draft", lambda: leave.create_draft(
            self.db, self.user.employee, LeaveInput(**data)))

    def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        """Run one model-requested tool call and return a JSON-safe result.

        Refusals come back as {"error": ...} (the shape a model can react to)
        rather than raising. The result never contains another employee's data:
        every action is scoped to self.user, the logged-in identity.
        """
        arguments = {} if arguments is None else arguments
        if name not in _ALLOWED_ARGS:
            return {"error": f"Unknown tool: {name}"}
        if not isinstance(arguments, dict):
            return {"error": "Tool arguments must be an object."}
        extra = set(arguments) - _ALLOWED_ARGS[name]
        if extra:  # e.g. employee_id / user_id / status supplied by the model
            return {"error": f"Unexpected argument(s) for {name}: {', '.join(sorted(extra))}"}
        try:
            if name == "get_leave_balance":
                return {"balances": self.get_leave_balance()}
            if name == "get_leave_requests":
                return {"requests": [leave.serialize(r) for r in self.get_leave_requests()]}
            if name == "search_policy":
                question = arguments.get("question")
                category = arguments.get("category")
                if not isinstance(question, str) or not question.strip() or len(question) > 1000:
                    return {"error": "search_policy needs a question of 1-1000 characters."}
                if category is not None and category not in CATEGORIES:
                    return {"error": f"Unknown category: {category}"}
                result = self.search_policy(question.strip(), category)
                return {k: result[k] for k in ("answer", "citations", "mode", "confidence")}
            # create_leave_draft: LeaveInput + the leave rules validate everything.
            request = self.create_leave_draft(arguments)
            return {"draft": leave.serialize(request), "requires_confirmation": True,
                    "note": "Draft only. Nothing is submitted until the employee presses Confirm."}
        except HTTPException as error:
            return {"error": str(error.detail)}
        except ValidationError as error:
            return {"error": error.errors()[0]["msg"].removeprefix("Value error, ")}

    def execute_tool_calls(self, tool_calls: list[ToolCall]) -> list[dict]:
        """Run parsed native tool calls; return OpenAI-style tool result messages."""
        return [{"role": "tool", "tool_call_id": call.id,
                 "content": json.dumps(self.call_tool(call.name, call.arguments))}
                for call in tool_calls]
