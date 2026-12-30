import hashlib
import ipaddress
import hmac
import os
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.models import User

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(candidate.hex(), digest)


def create_token(user: User) -> str:
    settings = get_settings()
    expires = datetime.now(timezone.utc) + timedelta(minutes=settings.token_minutes)
    return jwt.encode({"sub": str(user.id), "exp": expires}, settings.jwt_secret, algorithm="HS256")


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    unauthorized = HTTPException(401, "Please sign in again")
    if not credentials:
        raise unauthorized
    try:
        payload = jwt.decode(credentials.credentials, get_settings().jwt_secret, algorithms=["HS256"],
                             options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise unauthorized
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):  # signed but malformed subject: 401, never a 500
        raise unauthorized
    user = db.get(User, user_id)  # role is read from the database, never from the token
    if not user:
        raise unauthorized
    return user


def hr_only(user: User = Depends(current_user)) -> User:
    if user.role != "hr":
        raise HTTPException(403, "HR access required")
    return user


def hr_documents_writable(user: User = Depends(hr_only)) -> User:
    """HR, plus the public-demo lock: with DEMO_READONLY_DOCS=true nobody can
    upload, archive or re-index policy documents, so a public HR demo login
    cannot poison or delete the policies. Leave approval is not affected."""
    if get_settings().demo_readonly_docs:
        raise HTTPException(403, "Document changes are disabled on the public demo")
    return user


_hits: dict[str, list[float]] = defaultdict(list)


def client_ip(request) -> str:
    """Rate-limit identity. Behind Render's proxy every visitor otherwise
    shares the proxy IP and one login/register bucket. Only when
    TRUST_PROXY_HEADERS=true (set on Render, never where the app is directly
    reachable) do we read CF-Connecting-IP, which Cloudflare sets and a
    client-supplied copy is rejected upstream. X-Forwarded-For is NOT used:
    proxies append to it, so its first entry is visitor-written and spoofable
    to rotate buckets. Invalid values fall back to the connection IP."""
    if get_settings().trust_proxy_headers:
        candidate = request.headers.get("cf-connecting-ip", "").strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return request.client.host if request.client else "unknown"

def rate_limit(key: str, limit: int, seconds: int) -> None:
    """In-memory limiter; enough for a single server process."""
    current = time.monotonic()
    _hits[key] = [t for t in _hits[key] if current - t < seconds]
    if len(_hits[key]) >= limit:
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    _hits[key].append(current)
