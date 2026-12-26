"""The only actions an agent may take. Identity comes from the login, never from the model."""
import time

from sqlalchemy import select

from app.ai.llm.schemas import Usage
from app.ai.rag import generator
from app.models import LeaveRequest
from app.schemas import LeaveInput
from app.services import leave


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
        return self._run("get_leave_request_status", lambda: list(self.db.scalars(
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
