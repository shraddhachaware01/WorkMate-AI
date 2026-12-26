import jwt

from conftest import PASSWORD, auth, weekday


def test_login_required(client):
    for path in ["/api/me", "/api/leave", "/api/documents", "/api/executions", "/api/hr/summary"]:
        assert client.get(path).status_code == 401


def test_forged_token_rejected(client):
    token = jwt.encode({"sub": "2", "exp": 9999999999}, "attacker-secret-" * 3, algorithm="HS256")
    assert client.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_wrong_password(client):
    body = {"email": "employee@technova.example", "password": "nope"}
    assert client.post("/api/auth/login", json=body).status_code == 401


def test_registration_cannot_choose_role(client):
    body = {"email": "new.person@technova.example", "password": PASSWORD,
            "full_name": "New Person", "department": "Finance", "role": "hr"}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 201
    assert response.json()["user"]["role"] == "employee"
    assert client.post("/api/auth/register", json=body).status_code == 409


def test_employee_blocked_from_hr(client, employee):
    assert client.get("/api/hr/summary", headers=employee).status_code == 403
    assert client.get("/api/hr/leave", headers=employee).status_code == 403
    assert client.post("/api/hr/leave/1/decision", headers=employee,
                       json={"decision": "approved"}).status_code == 403
    assert client.post("/api/documents", headers=employee,
                       files={"file": ("x.md", b"# x\n\ny")}).status_code == 403


def test_cannot_touch_other_peoples_records(client, employee):
    other = auth(client, "user005@technova.example")
    mine = client.post("/api/leave/drafts", headers=employee, json={
        "leave_type": "earned", "start_date": weekday(30), "end_date": weekday(30),
        "reason": "private"}).json()
    assert client.post(f"/api/leave/{mine['id']}/confirm", headers=other).status_code == 404
    assert client.post(f"/api/leave/{mine['id']}/cancel", headers=other).status_code == 404
    chat = client.post("/api/chat", headers=employee, json={"message": "my leave balance"}).json()
    cid = chat["conversation_id"]
    assert client.get(f"/api/conversations/{cid}", headers=other).status_code == 404
    assert client.post("/api/chat", headers=other,
                       json={"message": "hi", "conversation_id": cid}).status_code == 404


def test_login_rate_limit(client):
    body = {"email": "user009@technova.example", "password": "bad"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(10)]
    assert codes[-1] == 429
