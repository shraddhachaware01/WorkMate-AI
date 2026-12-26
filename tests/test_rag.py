import json
from pathlib import Path

import pytest

from app.ai.llm.prompts import UNKNOWN
from app.ai.rag import generator
from app.database.session import SessionLocal

CASES = json.loads((Path(__file__).resolve().parents[1] / "backend" / "app" / "ai" / "evaluation"
                    / "questions.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=[c["question"] for c in CASES])
def test_policy_question(case):
    with SessionLocal() as db:
        result = generator.answer(db, case["question"])
    if case["source"] is None:
        assert result["answer"] == UNKNOWN and not result["citations"]
    else:
        assert result["citations"][0]["title"] == case["source"]


def test_upload_and_cite(client, hr, employee):
    text = b"# Parking Policy\n\n## Bikes\n\nBicycle parking is located in basement B2."
    assert client.post("/api/documents", headers=hr,
                       files={"file": ("parking_policy.md", text)}).status_code == 201
    reply = client.post("/api/chat", headers=employee,
                        json={"message": "Where is bicycle parking?"}).json()
    assert reply["meta"]["citations"][0]["title"] == "Parking Policy"


def test_executions_are_recorded_and_private(client, hr):
    from conftest import auth
    person = auth(client, "user014@technova.example")
    client.post("/api/chat", headers=person, json={"message": "What is my leave balance?"})
    mine = client.get("/api/executions", headers=person).json()
    assert mine[0]["tools"][0]["tool"] == "get_leave_balance"
    seen_by_hr = client.get("/api/executions", headers=hr).json()
    assert seen_by_hr[0]["result"] == "(private)"
