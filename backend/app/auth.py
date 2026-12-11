"""Built-in accounts: argon2 password hashes, a signed JWT in an httpOnly cookie,
CSRF protection by a required custom header, a login rate limit, and role guards.

A session is bound to one organisation (the active org). Every tenant query uses ctx.org_id.
"""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Membership, Org, User

COOKIE = "sg_session"
CSRF_HEADER = "x-siteguard-csrf"
_ph = PasswordHasher()
ROLE_RANK = {"viewer": 0, "officer": 1, "admin": 2, "owner": 3}


def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(hash_: str, pw: str) -> bool:
    try:
        return _ph.verify(hash_, pw)
    except (VerifyMismatchError, InvalidHashError):
        return False


def validate_password(pw: str) -> None:
    if len(pw) < 10 or pw.isalpha() or pw.isdigit():
        raise HTTPException(422, "Password must be at least 10 characters and mix letters with "
                                 "numbers or symbols.")


def new_token() -> tuple[str, str]:
    """Returns (token for the link, sha256 stored in the DB)."""
    t = secrets.token_urlsafe(32)
    return t, hashlib.sha256(t.encode()).hexdigest()


def token_hash(t: str) -> str:
    return hashlib.sha256(t.encode()).hexdigest()


# ---------- login rate limit (per replica, in memory) ----------
_attempts: dict[str, list[float]] = {}
_lock = threading.Lock()
MAX_ATTEMPTS, WINDOW_S = 8, 15 * 60


def check_rate_limit(key: str) -> None:
    now = time.time()
    with _lock:
        hits = [t for t in _attempts.get(key, []) if now - t < WINDOW_S]
        _attempts[key] = hits
        if len(hits) >= MAX_ATTEMPTS:
            raise HTTPException(429, "Too many login attempts. Try again in 15 minutes.")


def record_failure(key: str) -> None:
    with _lock:
        _attempts.setdefault(key, []).append(time.time())


def clear_failures(key: str) -> None:
    with _lock:
        _attempts.pop(key, None)


# ---------- session cookie ----------
def issue_session(resp: Response, user: User, org_id: uuid.UUID) -> None:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(hours=s.session_hours)
    token = jwt.encode({"sub": str(user.id), "org": str(org_id), "ver": user.token_version,
                        "exp": exp}, s.jwt_secret, algorithm="HS256")
    resp.set_cookie(COOKIE, token, httponly=True, secure=s.cookie_secure, samesite="lax",
                    max_age=s.session_hours * 3600, path="/")


def clear_session(resp: Response) -> None:
    resp.delete_cookie(COOKIE, path="/")


@dataclass
class Ctx:
    user: User
    membership: Membership

    @property
    def org(self) -> Org:
        return self.membership.org

    @property
    def org_id(self) -> uuid.UUID:
        return self.membership.org_id

    @property
    def role(self) -> str:
        return self.membership.role

    def at_least(self, role: str) -> bool:
        return ROLE_RANK[self.role] >= ROLE_RANK[role]


def current(request: Request, db: Session = Depends(get_db)) -> Ctx:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Not signed in")
    try:
        data = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
        user_id, org_id = uuid.UUID(data["sub"]), uuid.UUID(data["org"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(401, "Session expired, please sign in again") from exc
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get(CSRF_HEADER) != "1":
        raise HTTPException(403, "Missing CSRF header")
    m = db.scalar(select(Membership).where(Membership.user_id == user_id,
                                           Membership.org_id == org_id))
    if not m or not m.is_active or not m.user.is_active or m.user.token_version != data.get("ver"):
        raise HTTPException(401, "Session no longer valid, please sign in again")
    return Ctx(user=m.user, membership=m)


def require(role: str):
    def dep(ctx: Ctx = Depends(current)) -> Ctx:
        if not ctx.at_least(role):
            raise HTTPException(403, f"This needs the {role} role or higher")
        return ctx
    return dep
