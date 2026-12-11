"""Company settings, team, invites, password-reset links, activity log."""

from __future__ import annotations

from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import Ctx, current, new_token, require
from ..config import get_settings
from ..db import get_db
from ..models import ROLES, ActivityLog, Invite, Membership, Org, User, utcnow
from ..services.common import log_activity, usage
from .common import iso, owned, user_brief

router = APIRouter(prefix="/api/org", tags=["org"])


def _check_tz(tz: str) -> str:
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise HTTPException(422, f"Unknown timezone {tz}") from exc
    return tz


@router.get("")
def get_org(ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    o = ctx.org
    return {"id": str(o.id), "name": o.name, "timezone": o.timezone, "plan": o.plan,
            "usage": usage(db, o), "created_at": iso(o.created_at)}


class OrgPatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    timezone: str | None = None


@router.patch("")
def patch_org(body: OrgPatch, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    org = db.get(Org, ctx.org_id)
    if body.name:
        org.name = body.name.strip()
    if body.timezone:
        org.timezone = _check_tz(body.timezone)
    log_activity(db, org.id, ctx.user.id, "org.updated", org.name, body.model_dump(exclude_none=True))
    db.commit()
    return {"ok": True}


@router.get("/members")
def members(ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(select(Membership).where(Membership.org_id == ctx.org_id)
                      .order_by(Membership.created_at)).all()
    return [{"id": str(m.id), "user": user_brief(m.user), "role": m.role, "is_active": m.is_active,
             "last_login_at": iso(m.user.last_login_at), "joined_at": iso(m.created_at)}
            for m in rows]


class MemberPatch(BaseModel):
    role: str | None = None
    is_active: bool | None = None


def _owners(db: Session, org_id) -> int:
    return db.scalar(select(func.count()).select_from(Membership).where(
        Membership.org_id == org_id, Membership.role == "owner", Membership.is_active.is_(True)))


@router.patch("/members/{member_id}")
def patch_member(member_id: str, body: MemberPatch, ctx: Ctx = Depends(require("admin")),
                 db: Session = Depends(get_db)):
    m = owned(db, Membership, member_id, ctx)
    if body.role is not None and body.role not in ROLES:
        raise HTTPException(422, "Unknown role")
    touches_owner = m.role == "owner" or body.role == "owner"
    if touches_owner and ctx.role != "owner":
        raise HTTPException(403, "Only an owner can change owners")
    losing_owner = m.role == "owner" and m.is_active and (
        (body.role and body.role != "owner") or body.is_active is False)
    if losing_owner and _owners(db, ctx.org_id) <= 1:
        raise HTTPException(409, "A company needs at least one active owner")
    if body.role:
        m.role = body.role
    if body.is_active is not None:
        m.is_active = body.is_active
    log_activity(db, ctx.org_id, ctx.user.id, "member.updated", m.user.email,
                 body.model_dump(exclude_none=True))
    db.commit()
    return {"ok": True}


class InviteIn(BaseModel):
    email: EmailStr
    role: str = "officer"
    days_valid: int = Field(7, ge=1, le=30)


def _link(kind: str, token: str) -> str:
    return f"{get_settings().public_url.rstrip('/')}/{'invite' if kind == 'invite' else 'reset'}/{token}"


@router.post("/invites")
def create_invite(body: InviteIn, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    if body.role not in ROLES:
        raise HTTPException(422, "Unknown role")
    if body.role == "owner" and ctx.role != "owner":
        raise HTTPException(403, "Only an owner can invite owners")
    email = body.email.lower()
    existing = db.scalar(select(Membership).join(User).where(
        Membership.org_id == ctx.org_id, User.email == email, Membership.is_active.is_(True)))
    if existing:
        raise HTTPException(409, "This person is already a member")
    token, h = new_token()
    inv = Invite(org_id=ctx.org_id, email=email, role=body.role, token_hash=h, kind="invite",
                 expires_at=utcnow() + timedelta(days=body.days_valid), created_by=ctx.user.id)
    db.add(inv)
    log_activity(db, ctx.org_id, ctx.user.id, "invite.created", email, {"role": body.role})
    db.commit()
    return {"id": str(inv.id), "email": email, "role": body.role, "link": _link("invite", token),
            "expires_at": iso(inv.expires_at)}


@router.get("/invites")
def list_invites(ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Invite).where(Invite.org_id == ctx.org_id, Invite.kind == "invite",
                                           Invite.used_at.is_(None))
                      .order_by(Invite.created_at.desc())).all()
    return [{"id": str(i.id), "email": i.email, "role": i.role, "expires_at": iso(i.expires_at),
             "created_at": iso(i.created_at)} for i in rows]


@router.delete("/invites/{invite_id}")
def revoke_invite(invite_id: str, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    inv = owned(db, Invite, invite_id, ctx)
    inv.used_at = utcnow()
    inv.expires_at = utcnow()
    log_activity(db, ctx.org_id, ctx.user.id, "invite.revoked", inv.email)
    db.commit()
    return {"ok": True}


@router.post("/members/{member_id}/reset-link")
def reset_link(member_id: str, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    m = owned(db, Membership, member_id, ctx)
    if m.role == "owner" and ctx.role != "owner":
        raise HTTPException(403, "Only an owner can reset an owner's password")
    token, h = new_token()
    db.add(Invite(org_id=ctx.org_id, email=m.user.email, role=m.role, token_hash=h, kind="reset",
                  expires_at=utcnow() + timedelta(hours=24), created_by=ctx.user.id))
    log_activity(db, ctx.org_id, ctx.user.id, "member.reset_link", m.user.email)
    db.commit()
    return {"link": _link("reset", token), "expires_in_hours": 24}


@router.get("/activity")
def activity(limit: int = 100, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(ActivityLog).where(ActivityLog.org_id == ctx.org_id)
                      .order_by(ActivityLog.created_at.desc()).limit(min(limit, 500))).all()
    return [{"id": str(a.id), "action": a.action, "target": a.target, "details": a.details,
             "user": user_brief(a.user), "created_at": iso(a.created_at)} for a in rows]
