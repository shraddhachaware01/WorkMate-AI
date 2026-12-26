"""Aggregate LLM/agent monitoring: GET /api/executions/summary."""
from sqlalchemy import select

from app.database.session import SessionLocal
from app.models import AgentExecution, User
from conftest import PASSWORD


def test_summary_aggregates_own_runs_only(client, hr):
    body = {"email": "summary.person@technova.example", "password": PASSWORD,
            "full_name": "Summary Person", "department": "Finance"}
    registered = client.post("/api/auth/register", json=body)
    assert registered.status_code == 201, registered.text
    headers = {"Authorization": f"Bearer {registered.json()['token']}"}

    with SessionLocal() as db:
        user_id = db.scalar(select(User.id).where(User.email == body["email"]))
        db.add_all([
            AgentExecution(user_id=user_id, agent="Knowledge Assistant", status="completed",
                           states=["route", "policy"], tools=[], duration_ms=100,
                           tokens=56, prompt_tokens=50, completion_tokens=6, model="scripted"),
            AgentExecution(user_id=user_id, agent="Knowledge Assistant", status="failed",
                           states=["route"], tools=[], duration_ms=300,
                           tokens=10, prompt_tokens=8, completion_tokens=2, model="scripted",
                           error="LLMError"),
            AgentExecution(user_id=user_id, agent="Employee Information", status="completed",
                           states=["route", "balance"], tools=[], duration_ms=200),
        ])
        db.commit()

    summary = client.get("/api/executions/summary", headers=headers).json()
    assert summary["scope"] == "own"
    assert summary["executions"] == 3 and summary["executions_with_model"] == 2
    assert (summary["prompt_tokens"], summary["completion_tokens"],
            summary["total_tokens"]) == (58, 8, 66)
    assert summary["avg_duration_ms"] == 200
    assert summary["by_status"] == {"completed": 2, "failed": 1}
    assert summary["by_agent"] == {"Knowledge Assistant": 2, "Employee Information": 1}
    assert summary["by_model"] == [{"model": "scripted", "executions": 2, "prompt_tokens": 58,
                                     "completion_tokens": 8, "tokens": 66}]

    hr_summary = client.get("/api/executions/summary", headers=hr).json()
    assert hr_summary["scope"] == "all" and hr_summary["executions"] >= 3
    assert client.get("/api/executions/summary").status_code == 401
