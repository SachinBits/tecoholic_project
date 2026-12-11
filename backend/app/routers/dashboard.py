from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import Ctx, current
from ..db import get_db
from ..models import Audit, CorrectiveAction, Incident, Photo, Site
from ..services.common import usage
from .common import audit_json

router = APIRouter(prefix="/api", tags=["dashboard"])
OPEN = ("pending", "confirmed", "action_assigned")


@router.get("/dashboard")
def dashboard(days: int = 30, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    org = ctx.org_id
    since = datetime.now(timezone.utc) - timedelta(days=days)

    by_sev = dict(db.execute(select(Incident.severity, func.count()).where(
        Incident.org_id == org, Incident.status.in_(OPEN)).group_by(Incident.severity)).all())
    by_status = dict(db.execute(select(Incident.status, func.count()).where(
        Incident.org_id == org).group_by(Incident.status)).all())
    by_cat = dict(db.execute(select(Incident.category, func.count()).where(
        Incident.org_id == org, Incident.status != "rejected", Incident.created_at >= since)
        .group_by(Incident.category)).all())
    by_site = db.execute(select(Site.name, func.count()).join(Incident, Incident.site_id == Site.id)
                         .where(Incident.org_id == org, Incident.status.in_(OPEN))
                         .group_by(Site.name).order_by(func.count().desc()).limit(8)).all()

    created = db.scalars(select(Incident.created_at).where(
        Incident.org_id == org, Incident.status != "rejected", Incident.created_at >= since)).all()
    per_day: dict[str, int] = {}
    for c in created:
        k = c.date().isoformat()
        per_day[k] = per_day.get(k, 0) + 1
    start = (datetime.now(timezone.utc) - timedelta(days=days - 1)).date()
    trend = [{"date": (start + timedelta(days=n)).isoformat(),
              "incidents": per_day.get((start + timedelta(days=n)).isoformat(), 0)}
             for n in range(days)]

    overdue = db.scalar(select(func.count()).select_from(CorrectiveAction).where(
        CorrectiveAction.org_id == org, CorrectiveAction.status == "open",
        CorrectiveAction.due_date < date.today()))
    open_actions = db.scalar(select(func.count()).select_from(CorrectiveAction).where(
        CorrectiveAction.org_id == org, CorrectiveAction.status == "open"))
    decided = by_status.get("confirmed", 0) + by_status.get("action_assigned", 0) + \
        by_status.get("resolved", 0)
    rejected = by_status.get("rejected", 0)
    photos = db.scalar(select(func.count()).select_from(Photo).where(
        Photo.org_id == org, Photo.created_at >= since))
    recent = db.scalars(select(Audit).where(Audit.org_id == org)
                        .order_by(Audit.created_at.desc()).limit(5)).all()
    return {
        "open_by_severity": {s: by_sev.get(s, 0) for s in ("high", "medium", "low")},
        "pending_review": by_status.get("pending", 0),
        "open_actions": open_actions, "overdue_actions": overdue,
        "by_category": by_cat, "by_site": [{"site": n, "open": c} for n, c in by_site],
        "trend": trend, "photos_analysed": photos,
        "ai_precision": round(decided / (decided + rejected), 3) if decided + rejected else None,
        "usage": usage(db, ctx.org),
        "recent_audits": [audit_json(a) for a in recent],
    }
