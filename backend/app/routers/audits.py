"""Audits (site visits) and their photos. Upload → privacy filter → Blob → queue job."""

from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import Ctx, current, require
from ..config import get_settings
from ..db import get_db
from ..models import Audit, Incident, Photo, Report, Site
from ..privacy import filter_photo
from ..services.common import consume_photo_quota, log_activity, next_reference
from ..services.storage import PHOTOS, blobs, queue
from .common import audit_json, incident_json, owned, photo_json, report_json

router = APIRouter(prefix="/api", tags=["audits"])
log = logging.getLogger(__name__)


class AuditIn(BaseModel):
    site_id: str
    title: str = Field("", max_length=200)
    notes: str = Field("", max_length=5000)


@router.post("/audits")
def create_audit(body: AuditIn, ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    site = owned(db, Site, body.site_id, ctx)
    if not site.is_active:
        raise HTTPException(409, "This site is archived")
    a = Audit(org_id=ctx.org_id, site_id=site.id, reference=next_reference(db, ctx.org_id, "audit"),
              title=body.title.strip() or f"Site visit {datetime.now():%d %b %Y}",
              notes=body.notes, created_by=ctx.user.id, status="processing")
    db.add(a)
    db.flush()
    log_activity(db, ctx.org_id, ctx.user.id, "audit.created", a.reference)
    db.commit()
    return audit_json(a, photos=[], incidents=[])


@router.get("/audits")
def list_audits(site_id: str | None = None, status: str | None = None, limit: int = 50,
                offset: int = 0, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    q = select(Audit).where(Audit.org_id == ctx.org_id)
    if site_id:
        q = q.where(Audit.site_id == owned(db, Site, site_id, ctx).id)
    if status:
        q = q.where(Audit.status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(Audit.created_at.desc()).limit(min(limit, 200)).offset(offset)).all()
    ids = [a.id for a in rows]
    photos = dict(db.execute(select(Photo.audit_id, func.count()).where(Photo.audit_id.in_(ids))
                             .group_by(Photo.audit_id)).all()) if ids else {}
    incs = dict(db.execute(select(Incident.audit_id, func.count()).where(
        Incident.audit_id.in_(ids), Incident.status != "rejected").group_by(Incident.audit_id)).all()) if ids else {}
    return {"total": total, "items": [audit_json(a, photo_count=photos.get(a.id, 0),
                                                 incident_count=incs.get(a.id, 0)) for a in rows]}


@router.get("/audits/{audit_id}")
def get_audit(audit_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    a = owned(db, Audit, audit_id, ctx)
    photos = db.scalars(select(Photo).where(Photo.audit_id == a.id).order_by(Photo.created_at)).all()
    incs = db.scalars(select(Incident).where(Incident.audit_id == a.id)
                      .order_by(Incident.created_at)).all()
    rep = db.scalar(select(Report).where(Report.audit_id == a.id))
    return audit_json(a, photos=[photo_json(p) for p in photos],
                      incidents=[incident_json(i) for i in incs],
                      report=report_json(rep) if rep else None)


def _parse_time(value: str) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "")).replace(tzinfo=None, second=0,
                                                                     microsecond=0)
    except ValueError as exc:
        raise HTTPException(422, f"Bad capture time '{value}' (use YYYY-MM-DDTHH:MM)") from exc


@router.post("/audits/{audit_id}/photos")
async def upload_photos(audit_id: str, files: list[UploadFile] = File(...),
                        captured_at: list[str] = Form(default=[]),
                        ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    s = get_settings()
    a = owned(db, Audit, audit_id, ctx)
    if a.status == "reported":
        raise HTTPException(409, "This audit is already reported. Start a new audit.")
    existing = db.scalar(select(func.count()).select_from(Photo).where(Photo.audit_id == a.id))
    if existing + len(files) > s.max_photos_per_audit:
        raise HTTPException(413, f"An audit can have at most {s.max_photos_per_audit} photos")
    times = list(captured_at) + [""] * (len(files) - len(captured_at))

    prepared = []
    for f, t in zip(files, times):
        data = await f.read()
        if not data:
            raise HTTPException(422, f"{f.filename} is empty")
        if len(data) > s.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"{f.filename} is larger than {s.max_upload_mb} MB")
        try:
            filtered = filter_photo(data)  # faces blurred, metadata removed, BEFORE storage
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, f"{f.filename} is not a readable image") from exc
        officer_time = _parse_time(t)
        exif_time = _parse_time(filtered.exif_time) if filtered.exif_time else None
        prepared.append((f.filename or "photo.jpg", filtered, officer_time or exif_time,
                         "officer" if officer_time else ("exif" if exif_time else None)))

    consume_photo_quota(db, ctx.org, len(prepared))
    photos = []
    for name, filtered, when, source in prepared:
        p = Photo(org_id=ctx.org_id, audit_id=a.id, original_name=name[:300], captured_at=when,
                  time_source=source, faces_blurred=filtered.faces_blurred,
                  width=filtered.width, height=filtered.height, status="queued", blob_name="")
        db.add(p)
        db.flush()
        p.blob_name = f"{ctx.org_id}/{a.id}/{p.id}.jpg"
        blobs().put(PHOTOS, p.blob_name, filtered.jpeg, "image/jpeg")
        photos.append(p)
    a.status = "processing"
    log_activity(db, ctx.org_id, ctx.user.id, "audit.photos_uploaded", a.reference,
                 {"count": len(photos)})
    db.commit()  # rows must exist before the worker sees the jobs

    for p in photos:
        try:
            queue().send({"photo_id": str(p.id), "org_id": str(ctx.org_id)})
        except Exception as exc:  # noqa: BLE001
            log.exception("queue send failed")
            p.status, p.error = "failed", f"Could not queue the photo: {exc}"[:500]
    db.commit()
    return {"photos": [photo_json(p) for p in photos]}


@router.post("/photos/{photo_id}/retry")
def retry_photo(photo_id: str, ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    p = owned(db, Photo, photo_id, ctx)
    if p.status != "failed":
        raise HTTPException(409, "Only failed photos can be retried")
    p.status, p.error, p.attempts = "queued", None, 0
    a = db.get(Audit, p.audit_id)
    if a.status != "reported":
        a.status = "processing"
    db.commit()
    queue().send({"photo_id": str(p.id), "org_id": str(ctx.org_id)})
    return photo_json(p)


@router.get("/photos/{photo_id}")
def photo_detail(photo_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    return photo_json(owned(db, Photo, photo_id, ctx), detail=True)


@router.get("/photos/{photo_id}/image")
def photo_image(photo_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    p = owned(db, Photo, photo_id, ctx)
    return Response(blobs().get(PHOTOS, p.blob_name), media_type="image/jpeg",
                    headers={"Cache-Control": "private, max-age=3600"})


@router.delete("/audits/{audit_id}")
def delete_audit(audit_id: str, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    a = owned(db, Audit, audit_id, ctx)
    names = db.scalars(select(Photo.blob_name).where(Photo.audit_id == a.id)).all()
    ref = a.reference
    db.delete(a)
    log_activity(db, ctx.org_id, ctx.user.id, "audit.deleted", ref)
    db.commit()
    for n in names:
        try:
            blobs().delete(PHOTOS, n)
        except Exception:  # noqa: BLE001
            log.warning("could not delete blob %s", n)
    return {"ok": True}
