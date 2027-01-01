"""More try-to-break-it edges (2027-01-01 daily slice).

Mass assignment, replayed state transitions, login user-enumeration,
credential leakage in responses, document write/archive permissions,
upload type/size rejection, archived-document visibility, malformed ids,
and registration validation. Each test asserts behaviour the code already
promises; none of these duplicate test_security*.py, test_input_limits.py
or test_leave.py.
"""
from conftest import PASSWORD, auth, weekday


def _draft(client, headers, week, **extra):
    body = {"leave_type": "casual", "start_date": weekday(week),
            "end_date": weekday(week), "reason": "family", **extra}
    return client.post("/api/leave/drafts", headers=headers, json=body)


def test_leave_draft_ignores_smuggled_fields(client):
    person = auth(client, "user040@technova.example")
    response = _draft(client, person, 45, status="approved", employee_id=1,
                      days=99, id=999999, decided_by=1)
    assert response.status_code == 201
    draft = response.json()
    # Owner, status and day count come from the server, never the body.
    assert draft["status"] == "draft" and draft["days"] == 1
    assert draft["id"] != 999999
    mine = client.get("/api/leave", headers=person).json()["requests"]
    assert draft["id"] in {r["id"] for r in mine}
    client.post(f"/api/leave/{draft['id']}/cancel", headers=person)


def test_approved_leave_cannot_be_redecided_or_cancelled(client, hr):
    person = auth(client, "user041@technova.example")
    before = {b["leave_type"]: b["used"] for b in
              client.get("/api/leave", headers=person).json()["balances"]}
    draft = _draft(client, person, 46).json()
    assert client.post(f"/api/leave/{draft['id']}/confirm",
                       headers=person).status_code == 200
    assert client.post(f"/api/hr/leave/{draft['id']}/decision", headers=hr,
                       json={"decision": "approved"}).status_code == 200
    # Replaying the decision (either way) must not charge the balance twice.
    for decision in ("approved", "rejected"):
        assert client.post(f"/api/hr/leave/{draft['id']}/decision", headers=hr,
                           json={"decision": decision}).status_code == 409
    assert client.post(f"/api/leave/{draft['id']}/cancel",
                       headers=person).status_code == 409
    after = {b["leave_type"]: b["used"] for b in
             client.get("/api/leave", headers=person).json()["balances"]}
    assert after["casual"] == before["casual"] + 1


def test_hr_cannot_decide_a_draft(client, hr):
    person = auth(client, "user042@technova.example")
    draft = _draft(client, person, 47).json()
    assert client.post(f"/api/hr/leave/{draft['id']}/decision", headers=hr,
                       json={"decision": "approved"}).status_code == 409
    mine = client.get("/api/leave", headers=person).json()["requests"]
    assert next(r for r in mine if r["id"] == draft["id"])["status"] == "draft"
    client.post(f"/api/leave/{draft['id']}/cancel", headers=person)


def test_confirm_cannot_be_replayed(client):
    person = auth(client, "user043@technova.example")
    draft = _draft(client, person, 48).json()
    assert client.post(f"/api/leave/{draft['id']}/confirm",
                       headers=person).status_code == 200
    assert client.post(f"/api/leave/{draft['id']}/confirm",
                       headers=person).status_code == 409
    assert client.post(f"/api/leave/{draft['id']}/cancel",
                       headers=person).status_code == 200


def test_login_does_not_reveal_whether_email_exists(client):
    unknown = client.post("/api/auth/login", json={
        "email": "nobody@technova.example", "password": PASSWORD})
    wrong = client.post("/api/auth/login", json={
        "email": "employee@technova.example", "password": "wrong-password"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()
    # Injection-shaped credentials are just wrong credentials / bad input.
    injected = client.post("/api/auth/login", json={
        "email": "employee@technova.example", "password": "' OR '1'='1"})
    assert injected.status_code == 401
    assert client.post("/api/auth/login", json={
        "email": "' OR '1'='1", "password": PASSWORD}).status_code == 422


def test_profile_responses_never_include_password_hash(client, employee):
    login = client.post("/api/auth/login", json={
        "email": "employee@technova.example", "password": PASSWORD})
    me = client.get("/api/me", headers=employee)
    for response in (login, me):
        assert "password" not in response.text.lower()
    assert set(me.json()) == {"id", "email", "role", "full_name", "title",
                              "department", "joined_on"}


def test_employee_cannot_archive_or_reindex_documents(client, employee):
    docs = client.get("/api/documents", headers=employee).json()
    assert docs
    assert client.post(f"/api/documents/{docs[0]['id']}/archive",
                       headers=employee).status_code == 403
    assert client.post("/api/documents/reindex",
                       headers=employee).status_code == 403
    assert client.get("/api/documents", headers=employee).json()


def test_hr_upload_rejects_bad_type_and_oversized_file(client, hr):
    bad_type = client.post("/api/documents", headers=hr, files={
        "file": ("evil.html", b"<script>alert(1)</script>")})
    assert bad_type.status_code == 415
    oversized = client.post("/api/documents", headers=hr, files={
        "file": ("big.md", b"# Big\n\n" + b"x" * 2_000_001)})
    assert oversized.status_code == 413


def test_archived_document_hidden_from_employee_but_not_hr(client, employee, hr):
    created = client.post("/api/documents", headers=hr, files={
        "file": ("security_probe_guide.md",
                 b"# Security Probe Guide\n\n## Note\n\nArchived visibility probe.")})
    assert created.status_code == 201
    doc_id = created.json()["id"]
    assert client.post(f"/api/documents/{doc_id}/archive",
                       headers=hr).status_code == 200
    assert client.get(f"/api/documents/{doc_id}",
                      headers=employee).status_code == 404
    listed = client.get("/api/documents", headers=employee).json()
    assert doc_id not in {d["id"] for d in listed}
    assert client.get(f"/api/documents/{doc_id}", headers=hr).status_code == 200


def test_malformed_ids_get_422_not_500(client, employee):
    assert client.get("/api/documents/abc", headers=employee).status_code == 422
    assert client.post("/api/leave/abc/confirm",
                       headers=employee).status_code == 422
    assert client.get("/api/conversations/abc",
                      headers=employee).status_code == 422
    assert client.post("/api/chat", headers=employee, json={
        "message": "hi", "conversation_id": "abc"}).status_code == 422


def test_registration_validation_and_case_insensitive_duplicate(client):
    base = {"email": "brand.new@technova.example", "password": PASSWORD,
            "full_name": "Brand New", "department": "Finance"}
    assert client.post("/api/auth/register", json={
        **base, "password": "short"}).status_code == 422
    assert client.post("/api/auth/register", json={
        **base, "department": "No Such Department"}).status_code == 422
    # An existing account under different casing is still a duplicate.
    assert client.post("/api/auth/register", json={
        **base, "email": "EMPLOYEE@technova.example"}).status_code == 409
