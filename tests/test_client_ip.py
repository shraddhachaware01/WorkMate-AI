"""Rate-limit IP: CF-Connecting-IP only when explicitly trusted.

X-Forwarded-For is never used: proxies append to it, so its first entry is
visitor-written and spoofable to rotate rate-limit buckets.
"""
from types import SimpleNamespace

from app.config import get_settings
from app.services.security import client_ip


def fake_request(host="10.0.0.1", headers=None):
    return SimpleNamespace(client=SimpleNamespace(host=host),
                           headers=headers or {})


def test_headers_ignored_by_default(monkeypatch):
    monkeypatch.setattr(get_settings(), "trust_proxy_headers", False)
    req = fake_request(headers={"cf-connecting-ip": "1.2.3.4"})
    assert client_ip(req) == "10.0.0.1"


def test_cf_header_when_trusted(monkeypatch):
    monkeypatch.setattr(get_settings(), "trust_proxy_headers", True)
    req = fake_request(headers={"cf-connecting-ip": "1.2.3.4"})
    assert client_ip(req) == "1.2.3.4"


def test_forwarded_for_never_used(monkeypatch):
    monkeypatch.setattr(get_settings(), "trust_proxy_headers", True)
    req = fake_request(headers={"x-forwarded-for": "1.2.3.4, 10.0.0.1"})
    assert client_ip(req) == "10.0.0.1"


def test_invalid_or_missing_cf_header_falls_back(monkeypatch):
    monkeypatch.setattr(get_settings(), "trust_proxy_headers", True)
    assert client_ip(fake_request()) == "10.0.0.1"
    bad = fake_request(headers={"cf-connecting-ip": "not-an-ip"})
    assert client_ip(bad) == "10.0.0.1"
