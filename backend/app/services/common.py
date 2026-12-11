"""Small shared helpers: human references, usage quota, activity log."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import ActivityLog, Counter, Org, UsageCounter

PREFIX = {"audit": "AUD", "incident": "INC", "report": "RPT"}


def next_reference(db: Session, org_id: uuid.UUID, kind: str) -> str:
    year = datetime.now(timezone.utc).year
    stmt = select(Counter).where(Counter.org_id == org_id, Counter.kind == kind,
                                 Counter.year == year).with_for_update()
    c = db.scalar(stmt)
    if c is None:
        try:
            with db.begin_nested():
                c = Counter(org_id=org_id, kind=kind, year=year, value=0)
                db.add(c)
        except IntegrityError:
            c = db.scalar(stmt)
    c.value += 1
    db.flush()
    return f"{PREFIX[kind]}-{year}-{c.value:04d}"


def month_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def usage(db: Session, org: Org) -> dict:
    u = db.scalar(select(UsageCounter).where(UsageCounter.org_id == org.id,
                                             UsageCounter.month == month_key()))
    used = u.photos if u else 0
    return {"month": month_key(), "photos_used": used, "photo_quota": org.monthly_photo_quota,
            "photos_left": max(0, org.monthly_photo_quota - used)}


def consume_photo_quota(db: Session, org: Org, n: int) -> None:
    stmt = select(UsageCounter).where(UsageCounter.org_id == org.id,
                                      UsageCounter.month == month_key()).with_for_update()
    u = db.scalar(stmt)
    if u is None:
        try:
            with db.begin_nested():
                u = UsageCounter(org_id=org.id, month=month_key(), photos=0)
                db.add(u)
        except IntegrityError:
            u = db.scalar(stmt)
    if u.photos + n > org.monthly_photo_quota:
        raise HTTPException(402, f"Monthly photo limit reached ({org.monthly_photo_quota}). "
                                 f"{max(0, org.monthly_photo_quota - u.photos)} left this month.")
    u.photos += n
    db.flush()


def log_activity(db: Session, org_id, user_id, action: str, target: str = "",
                 details: dict | None = None) -> None:
    db.add(ActivityLog(org_id=org_id, user_id=user_id, action=action, target=target,
                       details=details))
