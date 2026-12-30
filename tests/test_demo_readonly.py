"""Public-demo document lock (DEMO_READONLY_DOCS).

With the flag on, even HR gets 403 on upload/archive/re-index, so the public
HR demo login cannot poison or delete policies. HR leave approval must keep
working. With the flag off (local default) HR uploads work as before.
"""
import pytest

from app.config import get_settings
from conftest import auth, weekday

BLOCKED = "Document changes are disabled on the public demo"


@pytest.fixture
def readonly_docs(monkeypatch):
    # get_settings() is lru_cached; patch the shared settings object.
    monkeypatch.setattr(get_settings(), "demo_readonly_docs", True)


def upload(client, headers, name="demo_lock_guide.md"):
    return client.post("/api/documents", headers=headers,
                       files={"file": (name, b"# Guide\n\n## Note\n\nDemo lock test.")})


def test_flag_on_blocks_hr_upload(client, hr, readonly_docs):
    response = upload(client, hr)
    assert response.status_code == 403
    assert response.json()["detail"] == BLOCKED


def test_flag_on_blocks_hr_reindex(client, hr, readonly_docs):
    response = client.post("/api/documents/reindex", headers=hr)
    assert response.status_code == 403
    assert response.json()["detail"] == BLOCKED


def test_flag_on_blocks_hr_archive(client, hr, readonly_docs):
    docs = client.get("/api/documents", headers=hr).json()
    response = client.post(f"/api/documents/{docs[0]['id']}/archive", headers=hr)
    assert response.status_code == 403
    assert response.json()["detail"] == BLOCKED
    # the document is still there afterwards
    assert client.get("/api/documents", headers=hr).json()


def test_flag_on_employee_still_forbidden(client, employee, readonly_docs):
    assert upload(client, employee).status_code == 403
    assert client.post("/api/documents/reindex", headers=employee).status_code == 403


def test_flag_on_hr_leave_approval_still_works(client, hr, readonly_docs):
    person = auth(client, "user014@technova.example")
    request = client.post("/api/leave/drafts", headers=person, json={
        "leave_type": "casual", "start_date": weekday(18), "end_date": weekday(18),
        "reason": "family"}).json()
    assert client.post(f"/api/leave/{request['id']}/confirm",
                       headers=person).json()["status"] == "pending"
    decided = client.post(f"/api/hr/leave/{request['id']}/decision", headers=hr,
                          json={"decision": "approved"})
    assert decided.status_code == 200
    assert decided.json()["status"] == "approved"


def test_flag_off_hr_upload_still_works(client, hr):
    assert get_settings().demo_readonly_docs is False
    assert upload(client, hr, "demo_lock_off_guide.md").status_code == 201
