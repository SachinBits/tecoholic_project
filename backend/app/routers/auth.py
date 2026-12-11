"""Sign up, sign in, sessions, invites and password resets."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import (Ctx, check_rate_limit, clear_failures, clear_session, current, hash_password,
                    issue_session, record_failure, token_hash, validate_password, verify_password)
from ..config import get_settings
from ..db import get_db
from ..models import Invite, Membership, Org, User, utcnow
from ..services.common import log_activity, usage

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SignupIn(BaseModel):
    company: str = Field(min_length=2, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    org_id: uuid.UUID | None = None


def _me(ctx: Ctx, db: Session) -> dict:
    memberships = db.scalars(select(Membership).where(Membership.user_id == ctx.user.id,
                                                      Membership.is_active.is_(True))).all()
    return {
        "user": {"id": str(ctx.user.id), "name": ctx.user.name, "email": ctx.user.email},
        "org": {"id": str(ctx.org.id), "name": ctx.org.name, "timezone": ctx.org.timezone,
                "plan": ctx.org.plan},
        "role": ctx.role,
        "usage": usage(db, ctx.org),
        "orgs": [{"id": str(m.org_id), "name": m.org.name, "role": m.role} for m in memberships],
    }


@router.post("/signup")
def signup(body: SignupIn, resp: Response, db: Session = Depends(get_db)):
    validate_password(body.password)
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists. Sign in instead.")
    org = Org(name=body.company.strip(), monthly_photo_quota=get_settings().monthly_photo_quota)
    user = User(email=email, name=body.name.strip(), password_hash=hash_password(body.password),
                last_login_at=utcnow())
    db.add_all([org, user])
    db.flush()
    m = Membership(org_id=org.id, user_id=user.id, role="owner")
    db.add(m)
    log_activity(db, org.id, user.id, "org.created", org.name)
    db.commit()
    issue_session(resp, user, org.id)
    return _me(Ctx(user=user, membership=db.get(Membership, m.id)), db)


@router.post("/login")
def login(body: LoginIn, request: Request, resp: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    key = f"{request.client.host if request.client else '-'}:{email}"
    check_rate_limit(key)
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active or not verify_password(user.password_hash, body.password):
        record_failure(key)
        raise HTTPException(401, "Wrong email or password")
    q = select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True))
    if body.org_id:
        q = q.where(Membership.org_id == body.org_id)
    m = db.scalars(q.order_by(Membership.created_at)).first()
    if not m:
        raise HTTPException(403, "Your account is not active in any company")
    clear_failures(key)
    user.last_login_at = utcnow()
    db.commit()
    issue_session(resp, user, m.org_id)
    return _me(Ctx(user=user, membership=m), db)


@router.post("/logout")
def logout(resp: Response):
    clear_session(resp)
    return {"ok": True}


@router.get("/me")
def me(ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    return _me(ctx, db)


class SwitchIn(BaseModel):
    org_id: uuid.UUID


@router.post("/switch-org")
def switch_org(body: SwitchIn, resp: Response, ctx: Ctx = Depends(current),
               db: Session = Depends(get_db)):
    m = db.scalar(select(Membership).where(Membership.user_id == ctx.user.id,
                                           Membership.org_id == body.org_id,
                                           Membership.is_active.is_(True)))
    if not m:
        raise HTTPException(404, "Not a member of that company")
    issue_session(resp, ctx.user, m.org_id)
    return _me(Ctx(user=ctx.user, membership=m), db)


class PasswordIn(BaseModel):
    current_password: str
    new_password: str


@router.post("/change-password")
def change_password(body: PasswordIn, resp: Response, ctx: Ctx = Depends(current),
                    db: Session = Depends(get_db)):
    if not verify_password(ctx.user.password_hash, body.current_password):
        raise HTTPException(400, "Current password is wrong")
    validate_password(body.new_password)
    user = db.get(User, ctx.user.id)
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1  # signs out other sessions
    log_activity(db, ctx.org_id, user.id, "user.password_changed", user.email)
    db.commit()
    issue_session(resp, user, ctx.org_id)
    return {"ok": True}


# ---------- invite and reset links (public, token-based) ----------
def _valid_token(db: Session, token: str) -> Invite:
    inv = db.scalar(select(Invite).where(Invite.token_hash == token_hash(token)))
    exp = inv.expires_at if inv else None
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if not inv or inv.used_at or exp < datetime.now(timezone.utc):
        raise HTTPException(404, "This link is invalid or has expired. Ask your admin for a new one.")
    return inv


@router.get("/links/{token}")
def link_info(token: str, db: Session = Depends(get_db)):
    inv = _valid_token(db, token)
    org = db.get(Org, inv.org_id)
    exists = db.scalar(select(User).where(User.email == inv.email)) is not None
    return {"kind": inv.kind, "email": inv.email, "role": inv.role, "company": org.name,
            "account_exists": exists}


class AcceptIn(BaseModel):
    name: str = ""
    password: str


@router.post("/links/{token}/accept")
def accept_link(token: str, body: AcceptIn, resp: Response, db: Session = Depends(get_db)):
    inv = _valid_token(db, token)
    user = db.scalar(select(User).where(User.email == inv.email))
    if inv.kind == "reset":
        if not user:
            raise HTTPException(404, "Account not found")
        validate_password(body.password)
        user.password_hash = hash_password(body.password)
        user.token_version += 1
        action = "user.password_reset"
    elif user:  # existing account joins another company: prove it is theirs
        if not verify_password(user.password_hash, body.password):
            raise HTTPException(401, "Enter the password of your existing SiteGuard account")
        action = "member.joined"
    else:
        validate_password(body.password)
        if not body.name.strip():
            raise HTTPException(422, "Enter your name")
        user = User(email=inv.email, name=body.name.strip(),
                    password_hash=hash_password(body.password))
        db.add(user)
        db.flush()
        action = "member.joined"

    m = db.scalar(select(Membership).where(Membership.org_id == inv.org_id,
                                           Membership.user_id == user.id))
    if inv.kind == "invite":
        if m:
            m.is_active, m.role = True, inv.role
        else:
            m = Membership(org_id=inv.org_id, user_id=user.id, role=inv.role)
            db.add(m)
    elif not m:
        raise HTTPException(403, "Not a member of this company")
    inv.used_at = utcnow()
    user.last_login_at = utcnow()
    db.flush()
    log_activity(db, inv.org_id, user.id, action, user.email)
    db.commit()
    m = db.scalar(select(Membership).where(Membership.org_id == inv.org_id,
                                           Membership.user_id == user.id))
    issue_session(resp, user, inv.org_id)
    return _me(Ctx(user=user, membership=m), db)
