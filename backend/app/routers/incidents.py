"""Incident workflow: pending → confirmed / rejected → action_assigned → resolved.
Corrective actions with assignee, due date and closing evidence."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..auth import Ctx, current, require
from ..db import get_db
from ..models import (CATEGORIES, SEVERITIES, Audit, CorrectiveAction, Incident, IncidentEvent,
                      Membership, Photo, Site, utcnow)
from ..privacy import filter_photo
from ..rules import load_rules
from ..services.common import log_activity
from ..services.storage import EVIDENCE, blobs
from .common import action_json, event_json, incident_json, owned, photo_json

router = APIRouter(prefix="/api", tags=["incidents"])


@router.get("/incidents")
def list_incidents(status: str | None = None, severity: str | None = None,
                   category: str | None = None, site_id: str | None = None,
                   audit_id: str | None = None, q: str | None = None, limit: int = 50,
                   offset: int = 0, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    stmt = select(Incident).where(Incident.org_id == ctx.org_id)
    if status == "open":
        stmt = stmt.where(Incident.status.in_(("pending", "confirmed", "action_assigned")))
    elif status:
        stmt = stmt.where(Incident.status == status)
    if severity:
        stmt = stmt.where(Incident.severity == severity)
    if category:
        stmt = stmt.where(Incident.category == category)
    if site_id:
        stmt = stmt.where(Incident.site_id == owned(db, Site, site_id, ctx).id)
    if audit_id:
        stmt = stmt.where(Incident.audit_id == owned(db, Audit, audit_id, ctx).id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Incident.description.ilike(like), Incident.reference.ilike(like),
                              Incident.rule_id.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Incident.created_at.desc()).limit(min(limit, 200))
                      .offset(offset)).all()
    return {"total": total, "items": [incident_json(i) for i in rows]}


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    i = owned(db, Incident, incident_id, ctx)
    events = db.scalars(select(IncidentEvent).where(IncidentEvent.incident_id == i.id)
                        .order_by(IncidentEvent.created_at)).all()
    actions = db.scalars(select(CorrectiveAction).where(CorrectiveAction.incident_id == i.id)
                         .order_by(CorrectiveAction.created_at)).all()
    rule = load_rules().get(i.rule_id)
    return {**incident_json(i), "events": [event_json(e) for e in events],
            "actions": [action_json(a) for a in actions],
            "photo": photo_json(db.get(Photo, i.photo_id)),
            "rule_text": rule.text if rule else None,
            "audit_reference": db.get(Audit, i.audit_id).reference}


class ManualIncidentIn(BaseModel):
    category: str
    severity: str = "medium"
    description: str = Field(min_length=3, max_length=2000)
    workers_affected: int = 0


@router.post("/photos/{photo_id}/incidents")
def add_missed_incident(photo_id: str, body: ManualIncidentIn, ctx: Ctx = Depends(require("officer")),
                        db: Session = Depends(get_db)):
    """An issue the AI missed. Logged as confirmed, source=officer (counts as a false
    negative in the accuracy metrics)."""
    from ..rules import DEFAULT_RULE
    from ..services.common import next_reference

    p = owned(db, Photo, photo_id, ctx)
    if p.status != "done":
        raise HTTPException(409, "Wait until the photo has been analysed")
    if body.category not in CATEGORIES or body.severity not in SEVERITIES:
        raise HTTPException(422, "Unknown category or severity")
    a = db.get(Audit, p.audit_id)
    if a.status == "reported":
        raise HTTPException(409, "This audit is already reported")
    rule_id = DEFAULT_RULE.get(body.category, "")
    rule = load_rules().get(rule_id)
    i = Incident(org_id=ctx.org_id, reference=next_reference(db, ctx.org_id, "incident"),
                 audit_id=a.id, photo_id=p.id, site_id=a.site_id, category=body.category,
                 severity=body.severity, description=body.description.strip(),
                 workers_affected=max(0, body.workers_affected), rule_id=rule_id,
                 rule_title=rule.title if rule else "", source="officer", status="confirmed",
                 decided_by=ctx.user.id, decided_at=utcnow())
    db.add(i)
    db.flush()
    db.add(IncidentEvent(org_id=ctx.org_id, incident_id=i.id, user_id=ctx.user.id,
                         kind="created", note="Added by an officer (missed by the AI)"))
    log_activity(db, ctx.org_id, ctx.user.id, "incident.added_by_officer", i.reference)
    db.commit()
    return incident_json(i)


class DecisionIn(BaseModel):
    decision: str  # confirm | reject
    note: str = Field("", max_length=2000)
    severity: str | None = None
    category: str | None = None


@router.post("/incidents/{incident_id}/decide")
def decide(incident_id: str, body: DecisionIn, ctx: Ctx = Depends(require("officer")),
           db: Session = Depends(get_db)):
    i = owned(db, Incident, incident_id, ctx)
    if i.source == "officer":
        raise HTTPException(409, "Officer-added incidents are already confirmed")
    if i.status not in ("pending", "confirmed", "rejected"):
        raise HTTPException(409, "This incident already has corrective actions")
    if body.decision not in ("confirm", "reject"):
        raise HTTPException(422, "decision must be confirm or reject")
    if body.severity:
        if body.severity not in SEVERITIES:
            raise HTTPException(422, "Unknown severity")
        i.severity = body.severity
    if body.category:
        if body.category not in CATEGORIES:
            raise HTTPException(422, "Unknown category")
        i.category = body.category
    i.status = "confirmed" if body.decision == "confirm" else "rejected"
    i.decided_by, i.decided_at = ctx.user.id, utcnow()
    db.add(IncidentEvent(org_id=ctx.org_id, incident_id=i.id, user_id=ctx.user.id,
                         kind=i.status, note=body.note))
    log_activity(db, ctx.org_id, ctx.user.id, f"incident.{i.status}", i.reference)
    db.commit()
    return incident_json(i)


class CommentIn(BaseModel):
    note: str = Field(min_length=1, max_length=4000)


@router.post("/incidents/{incident_id}/comments")
def comment(incident_id: str, body: CommentIn, ctx: Ctx = Depends(require("officer")),
            db: Session = Depends(get_db)):
    i = owned(db, Incident, incident_id, ctx)
    e = IncidentEvent(org_id=ctx.org_id, incident_id=i.id, user_id=ctx.user.id, kind="comment",
                      note=body.note.strip())
    db.add(e)
    db.commit()
    return event_json(e)


class ActionIn(BaseModel):
    description: str = Field(min_length=3, max_length=2000)
    assignee_id: str | None = None  # a user id in this company
    due_date: date | None = None


@router.post("/incidents/{incident_id}/actions")
def add_action(incident_id: str, body: ActionIn, ctx: Ctx = Depends(require("officer")),
               db: Session = Depends(get_db)):
    i = owned(db, Incident, incident_id, ctx)
    if i.status not in ("confirmed", "action_assigned"):
        raise HTTPException(409, "Confirm the incident before assigning actions")
    assignee = None
    if body.assignee_id:
        m = db.scalar(select(Membership).where(Membership.org_id == ctx.org_id,
                                               Membership.user_id == uuid.UUID(body.assignee_id),
                                               Membership.is_active.is_(True)))
        if not m:
            raise HTTPException(422, "Assignee is not an active member of this company")
        assignee = m.user_id
    a = CorrectiveAction(org_id=ctx.org_id, incident_id=i.id, description=body.description.strip(),
                         assignee_id=assignee, due_date=body.due_date, created_by=ctx.user.id)
    db.add(a)
    i.status = "action_assigned"
    db.add(IncidentEvent(org_id=ctx.org_id, incident_id=i.id, user_id=ctx.user.id,
                         kind="action_assigned", note=body.description.strip()))
    log_activity(db, ctx.org_id, ctx.user.id, "action.created", i.reference)
    db.commit()
    db.refresh(a)
    return action_json(a)


@router.get("/actions")
def list_actions(mine: bool = False, status: str | None = "open", ctx: Ctx = Depends(current),
                 db: Session = Depends(get_db)):
    stmt = select(CorrectiveAction).where(CorrectiveAction.org_id == ctx.org_id)
    if mine:
        stmt = stmt.where(CorrectiveAction.assignee_id == ctx.user.id)
    if status in ("open", "done"):
        stmt = stmt.where(CorrectiveAction.status == status)
    rows = db.scalars(stmt.order_by(CorrectiveAction.due_date.is_(None),
                                    CorrectiveAction.due_date, CorrectiveAction.created_at)).all()
    incs = {i.id: i for i in db.scalars(select(Incident).where(
        Incident.id.in_([a.incident_id for a in rows])))} if rows else {}
    today = date.today()
    return [{**action_json(a), "overdue": bool(a.status == "open" and a.due_date and a.due_date < today),
             "incident": {"id": str(a.incident_id), "reference": incs[a.incident_id].reference,
                          "severity": incs[a.incident_id].severity,
                          "category": incs[a.incident_id].category,
                          "site": incs[a.incident_id].site.name}} for a in rows]


@router.post("/actions/{action_id}/close")
async def close_action(action_id: str, note: str = Form(""), evidence: UploadFile | None = File(None),
                       ctx: Ctx = Depends(require("officer")), db: Session = Depends(get_db)):
    a = owned(db, CorrectiveAction, action_id, ctx)
    if a.status == "done":
        raise HTTPException(409, "Already closed")
    if evidence is not None and evidence.filename:
        data = await evidence.read()
        if len(data) > 15 * 1024 * 1024:
            raise HTTPException(413, "Evidence photo larger than 15 MB")
        try:
            jpeg = filter_photo(data).jpeg  # evidence photos are blurred too
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, "Evidence is not a readable image") from exc
        a.evidence_blob = f"{ctx.org_id}/actions/{a.id}.jpg"
        blobs().put(EVIDENCE, a.evidence_blob, jpeg, "image/jpeg")
    a.status, a.closed_note, a.closed_by, a.closed_at = "done", note.strip(), ctx.user.id, utcnow()
    i = db.get(Incident, a.incident_id)
    db.add(IncidentEvent(org_id=ctx.org_id, incident_id=i.id, user_id=ctx.user.id,
                         kind="action_closed", note=note.strip() or a.description))
    db.flush()
    still_open = db.scalar(select(func.count()).select_from(CorrectiveAction).where(
        CorrectiveAction.incident_id == i.id, CorrectiveAction.status == "open"))
    if not still_open:
        i.status = "resolved"
        db.add(IncidentEvent(org_id=ctx.org_id, incident_id=i.id, user_id=ctx.user.id,
                             kind="resolved", note="All corrective actions closed"))
    log_activity(db, ctx.org_id, ctx.user.id, "action.closed", i.reference)
    db.commit()
    return action_json(a)


@router.get("/actions/{action_id}/evidence")
def action_evidence(action_id: str, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    a = owned(db, CorrectiveAction, action_id, ctx)
    if not a.evidence_blob:
        raise HTTPException(404, "No evidence photo")
    return Response(blobs().get(EVIDENCE, a.evidence_blob), media_type="image/jpeg")
