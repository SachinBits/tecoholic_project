from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import Ctx, current, require
from ..db import get_db
from ..models import Audit, Incident, Site
from ..services.common import log_activity
from .common import owned, site_json
from .org import _check_tz

router = APIRouter(prefix="/api/sites", tags=["sites"])


class SiteIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    location: str = Field("", max_length=300)
    contractor: str = Field("", max_length=200)
    timezone: str = "Asia/Dubai"


class SitePatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    location: str | None = Field(None, max_length=300)
    contractor: str | None = Field(None, max_length=200)
    timezone: str | None = None
    is_active: bool | None = None


@router.get("")
def list_sites(include_inactive: bool = False, ctx: Ctx = Depends(current),
               db: Session = Depends(get_db)):
    q = select(Site).where(Site.org_id == ctx.org_id)
    if not include_inactive:
        q = q.where(Site.is_active.is_(True))
    sites = db.scalars(q.order_by(Site.name)).all()
    open_inc = dict(db.execute(
        select(Incident.site_id, func.count()).where(
            Incident.org_id == ctx.org_id,
            Incident.status.in_(("pending", "confirmed", "action_assigned")))
        .group_by(Incident.site_id)).all())
    audits = dict(db.execute(select(Audit.site_id, func.count()).where(
        Audit.org_id == ctx.org_id).group_by(Audit.site_id)).all())
    return [{**site_json(s), "open_incidents": open_inc.get(s.id, 0),
             "audits": audits.get(s.id, 0)} for s in sites]


@router.post("")
def create_site(body: SiteIn, ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    s = Site(org_id=ctx.org_id, name=body.name.strip(), location=body.location.strip(),
             contractor=body.contractor.strip(), timezone=_check_tz(body.timezone))
    db.add(s)
    db.flush()
    log_activity(db, ctx.org_id, ctx.user.id, "site.created", s.name)
    db.commit()
    return site_json(s)


@router.get("/{site_id}")
def get_site(site_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    return site_json(owned(db, Site, site_id, ctx))


@router.patch("/{site_id}")
def patch_site(site_id: str, body: SitePatch, ctx: Ctx = Depends(require("officer")),
               db: Session = Depends(get_db)):
    s = owned(db, Site, site_id, ctx)
    data = body.model_dump(exclude_none=True)
    if "timezone" in data:
        _check_tz(data["timezone"])
    for k, v in data.items():
        setattr(s, k, v.strip() if isinstance(v, str) else v)
    log_activity(db, ctx.org_id, ctx.user.id, "site.updated", s.name, data)
    db.commit()
    return site_json(s)
