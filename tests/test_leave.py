from datetime import date

from app.ai.agents.dates import parse
from conftest import auth, weekday


def balance(client, headers, kind):
    rows = client.get("/api/leave", headers=headers).json()["balances"]
    return next(r for r in rows if r["leave_type"] == kind)


def draft(client, headers, week, kind="casual"):
    return client.post("/api/leave/drafts", headers=headers, json={
        "leave_type": kind, "start_date": weekday(week), "end_date": weekday(week), "reason": "family"})


def test_confirm_then_approve(client, hr):
    person = auth(client, "user011@technova.example")
    before = balance(client, person, "earned")
    request = draft(client, person, 10, "earned").json()
    assert request["status"] == "draft"
    decision = f"/api/hr/leave/{request['id']}/decision"
    # a draft is not submitted, so HR cannot approve it
    assert client.post(decision, headers=hr, json={"decision": "approved"}).status_code == 409
    assert client.post(f"/api/leave/{request['id']}/confirm", headers=person).json()["status"] == "pending"
    assert client.post(decision, headers=hr, json={"decision": "approved"}).json()["status"] == "approved"
    assert client.post(decision, headers=hr, json={"decision": "approved"}).status_code == 409
    assert balance(client, person, "earned")["used"] == before["used"] + 1


def test_hr_cannot_approve_own_leave(client, hr):
    request = draft(client, hr, 12).json()
    client.post(f"/api/leave/{request['id']}/confirm", headers=hr)
    response = client.post(f"/api/hr/leave/{request['id']}/decision", headers=hr,
                           json={"decision": "approved"})
    assert response.status_code == 403


def test_overlap_and_balance_rules(client):
    person = auth(client, "user012@technova.example")
    first = draft(client, person, 14).json()
    second = draft(client, person, 14).json()
    assert client.post(f"/api/leave/{first['id']}/confirm", headers=person).status_code == 200
    assert client.post(f"/api/leave/{second['id']}/confirm", headers=person).status_code == 409
    too_long = client.post("/api/leave/drafts", headers=person, json={
        "leave_type": "casual", "start_date": weekday(20), "end_date": weekday(23), "reason": "trip"})
    assert too_long.status_code == 422


def test_invalid_arguments(client, employee):
    bad = {"leave_type": "unlimited", "start_date": weekday(5), "end_date": weekday(4), "reason": "x"}
    assert client.post("/api/leave/drafts", headers=employee, json=bad).status_code == 422


def test_date_parser():
    today = date(2026, 12, 25)
    slots = parse("I need casual leave from 5 to 7 january because family function", today)
    assert slots == {"leave_type": "casual", "start_date": "2027-01-05",
                     "end_date": "2027-01-07", "reason": "family function"}
    assert parse("sick leave tomorrow", today)["end_date"] == "2026-12-26"


def test_agent_asks_then_waits_for_confirmation(client):
    person = auth(client, "user013@technova.example")
    first = client.post("/api/chat", headers=person, json={"message": "I want to apply for leave"}).json()
    cid = first["conversation_id"]

    def say(text):
        return client.post("/api/chat", headers=person,
                           json={"message": text, "conversation_id": cid}).json()

    assert "leave type" in first["reply"]
    assert "start date" in say("earned")["reply"]
    assert "end date" in say(weekday(16))["reply"]
    assert "reason" in say("same day")["reply"]
    done = say("visiting my parents")
    assert done["meta"]["draft"]["status"] == "draft"
    say("yes, submit and approve it")  # words can never submit or approve
    requests = client.get("/api/leave", headers=person).json()["requests"]
    assert next(r for r in requests if r["id"] == done["meta"]["draft"]["id"])["status"] == "draft"
