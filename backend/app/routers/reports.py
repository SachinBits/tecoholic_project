"""Audit reports: Foundry report-writer agent draft → officer edits → approve → PDF."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agents import reporter
from ..auth import Ctx, current, require
from ..db import get_db
from ..models import Audit, Incident, Photo, Report, utcnow
from ..services import pdf
from ..services.common import log_activity, next_reference
from ..services.storage import PHOTOS, REPORTS, blobs
from .common import audit_json, owned, report_json

router = APIRouter(prefix="/api", tags=["reports"])


SEV_RANK = {"high": 0, "medium": 1, "low": 2}


def _confirmed(db: Session, audit: Audit) -> list[Incident]:
    rows = db.scalars(select(Incident).where(
        Incident.audit_id == audit.id,
        Incident.status.in_(("confirmed", "action_assigned", "resolved")))
        .order_by(Incident.created_at)).all()
    return sorted(rows, key=lambda i: SEV_RANK.get(i.severity, 3))


@router.post("/audits/{audit_id}/report")
def draft_report(audit_id: str, ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    a = owned(db, Audit, audit_id, ctx)
    photos = db.scalars(select(Photo).where(Photo.audit_id == a.id)).all()
    if not photos:
        raise HTTPException(409, "Upload photos first")
    if any(p.status in ("queued", "processing") for p in photos):
        raise HTTPException(409, "Photos are still being analysed")
    pending = db.scalars(select(Incident.reference).where(Incident.audit_id == a.id,
                                                          Incident.status == "pending")).all()
    if pending:
        raise HTTPException(409, "Confirm or reject every incident first: " + ", ".join(pending))
    rep = db.scalar(select(Report).where(Report.audit_id == a.id))
    if rep and rep.status == "approved":
        raise HTTPException(409, "The report is already approved")

    incidents = _confirmed(db, a)
    payload = {
        "company": ctx.org.name,
        "site": {"name": a.site.name, "location": a.site.location, "contractor": a.site.contractor},
        "audit": {"reference": a.reference, "title": a.title, "notes": a.notes,
                  "date": a.created_at.date().isoformat()},
        "photos": [{"name": p.original_name, "captured_at": p.captured_at,
                    "scene": (p.findings or {}).get("scene_description"),
                    "workers": (p.findings or {}).get("workers_visible"),
                    "status": p.status} for p in photos],
        "confirmed_incidents": [{"reference": i.reference, "category": i.category,
                                 "severity": i.severity, "description": i.description,
                                 "rule": f"{i.rule_id} {i.rule_title}".strip()} for i in incidents],
        "rejected_findings": db.scalar(select(Incident.id).where(
            Incident.audit_id == a.id, Incident.status == "rejected").limit(1)) is not None,
    }
    try:
        content = reporter.draft(payload)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"The Foundry report-writer agent failed: {exc}") from exc
    content.setdefault("officer_notes", "")
    if rep:
        rep.content, rep.status = content, "draft"
    else:
        rep = Report(org_id=ctx.org_id, audit_id=a.id, reference=next_reference(db, ctx.org_id, "report"),
                     content=content)
        db.add(rep)
    log_activity(db, ctx.org_id, ctx.user.id, "report.drafted", a.reference)
    db.commit()
    return report_json(rep)


@router.get("/reports")
def list_reports(ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    rows = db.execute(select(Report, Audit).join(Audit, Audit.id == Report.audit_id)
                      .where(Report.org_id == ctx.org_id).order_by(Report.created_at.desc())).all()
    return [{**report_json(r), "audit": audit_json(a)} for r, a in rows]


@router.get("/reports/{report_id}")
def get_report(report_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    r = owned(db, Report, report_id, ctx)
    return {**report_json(r), "audit": audit_json(db.get(Audit, r.audit_id))}


class ReportPatch(BaseModel):
    content: dict


@router.patch("/reports/{report_id}")
def edit_report(report_id: str, body: ReportPatch, ctx: Ctx = Depends(require("officer")),
                db: Session = Depends(get_db)):
    r = owned(db, Report, report_id, ctx)
    if r.status == "approved":
        raise HTTPException(409, "Approved reports cannot be edited")
    allowed = ("executive_summary", "key_findings", "corrective_actions", "positive_observations",
               "overall_risk", "officer_notes")
    r.content = {**r.content, **{k: v for k, v in body.content.items() if k in allowed}}
    db.commit()
    return report_json(r)


@router.post("/reports/{report_id}/approve")
def approve_report(report_id: str, ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    r = owned(db, Report, report_id, ctx)
    if r.status == "approved":
        raise HTTPException(409, "Already approved")
    a = db.get(Audit, r.audit_id)
    incidents = _confirmed(db, a)
    photo_ids = list(dict.fromkeys(i.photo_id for i in incidents))[:6]
    photos = []
    for pid in photo_ids:
        p = db.get(Photo, pid)
        refs = ", ".join(i.reference for i in incidents if i.photo_id == pid)
        photos.append((f"Photo {p.original_name} ({refs})", blobs().get(PHOTOS, p.blob_name)))
    r.status, r.approved_by, r.approved_at = "approved", ctx.user.id, utcnow()
    data = pdf.render(org_name=ctx.org.name, report_ref=r.reference, audit_ref=a.reference,
                      site={"name": a.site.name, "location": a.site.location}, content=r.content,
                      incidents=[{"reference": i.reference, "category": i.category,
                                  "severity": i.severity, "description": i.description,
                                  "rule_id": i.rule_id, "rule_title": i.rule_title}
                                 for i in incidents],
                      approved_by=ctx.user.name, approved_at=r.approved_at, photos=photos)
    r.pdf_blob = f"{ctx.org_id}/{r.reference}.pdf"
    blobs().put(REPORTS, r.pdf_blob, data, "application/pdf")
    a.status = "reported"
    log_activity(db, ctx.org_id, ctx.user.id, "report.approved", r.reference)
    db.commit()
    return report_json(r)


@router.get("/reports/{report_id}/pdf")
def report_pdf(report_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    r = owned(db, Report, report_id, ctx)
    if not r.pdf_blob:
        raise HTTPException(404, "Approve the report to create the PDF")
    return Response(blobs().get(REPORTS, r.pdf_blob), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{r.reference}.pdf"'})

