"""Input limits and security headers (2026-12-30 daily slice).

The schemas cap every user-controlled string; these tests prove the caps
are actually enforced at the API boundary (422, not silent truncation or
a 500), and that every response carries the security headers.
"""

from datetime import date, timedelta


def test_oversized_chat_message_rejected(client, employee):
    response = client.post("/api/chat", headers=employee,
                           json={"message": "x" * 1001})
    assert response.status_code == 422


def test_empty_chat_message_rejected(client, employee):
    response = client.post("/api/chat", headers=employee,
                           json={"message": ""})
    assert response.status_code == 422


def test_oversized_category_rejected(client, employee):
    response = client.post("/api/chat", headers=employee,
                           json={"message": "hello", "category": "c" * 41})
    assert response.status_code == 422


def test_leave_reason_limits(client, employee):
    start = (date.today() + timedelta(days=90)).isoformat()
    base = {"leave_type": "casual", "start_date": start, "end_date": start}
    too_short = client.post("/api/leave/drafts", headers=employee,
                            json={**base, "reason": "hi"})
    assert too_short.status_code == 422
    too_long = client.post("/api/leave/drafts", headers=employee,
                           json={**base, "reason": "r" * 501})
    assert too_long.status_code == 422


def test_leave_span_over_60_days_rejected(client, employee):
    start = date.today() + timedelta(days=90)
    response = client.post("/api/leave/drafts", headers=employee, json={
        "leave_type": "earned", "start_date": start.isoformat(),
        "end_date": (start + timedelta(days=61)).isoformat(),
        "reason": "long break"})
    assert response.status_code == 422


def test_unknown_leave_type_rejected(client, employee):
    start = (date.today() + timedelta(days=90)).isoformat()
    response = client.post("/api/leave/drafts", headers=employee, json={
        "leave_type": "unlimited", "start_date": start, "end_date": start,
        "reason": "family"})
    assert response.status_code == 422


def test_security_headers_on_every_response(client, employee):
    for response in (client.get("/api/health"),
                     client.get("/api/me", headers=employee),
                     client.get("/api/me")):  # even the 401
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
