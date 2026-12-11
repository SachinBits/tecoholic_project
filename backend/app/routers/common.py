"""Tenant-safe lookups and JSON serializers shared by the routers."""

from __future__ import annotations

import uuid
from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..auth import Ctx
from ..models import (Audit, CorrectiveAction, Incident, IncidentEvent, Photo, PolicyDocument,
                      Report, Site, User)

T = TypeVar("T")


def owned(db: Session, model: type[T], id_: str | uuid.UUID, ctx: Ctx) -> T:
    """Fetch a row of the caller's organisation or 404 (never reveals other tenants' rows)."""
    try:
        key = id_ if isinstance(id_, uuid.UUID) else uuid.UUID(str(id_))
    except ValueError as exc:
        raise HTTPException(404, "Not found") from exc
    obj = db.get(model, key)
    if obj is None or getattr(obj, "org_id", None) != ctx.org_id:
        raise HTTPException(404, "Not found")
    return obj


def iso(d):
    return d.isoformat() if d else None


def user_brief(u: User | None) -> dict | None:
    return {"id": str(u.id), "name": u.name, "email": u.email} if u else None


def site_json(s: Site) -> dict:
    return {"id": str(s.id), "name": s.name, "location": s.location, "contractor": s.contractor,
            "timezone": s.timezone, "is_active": s.is_active, "created_at": iso(s.created_at)}


def audit_json(a: Audit, **extra) -> dict:
    return {"id": str(a.id), "reference": a.reference, "title": a.title, "notes": a.notes,
            "status": a.status, "site": site_json(a.site), "created_at": iso(a.created_at),
            "created_by": str(a.created_by), **extra}


def photo_json(p: Photo, detail: bool = False) -> dict:
    d = {"id": str(p.id), "audit_id": str(p.audit_id), "original_name": p.original_name,
         "captured_at": iso(p.captured_at), "time_source": p.time_source,
         "faces_blurred": p.faces_blurred, "status": p.status, "error": p.error,
         "attempts": p.attempts, "findings": p.findings, "heat": p.heat,
         "agent_reply": p.agent_reply, "citations": p.citations or [],
         "duration_s": p.duration_s, "created_at": iso(p.created_at)}
    if detail:
        d["trace"] = p.trace or []
        d["response_id"] = p.response_id
    return d


def incident_json(i: Incident) -> dict:
    return {"id": str(i.id), "reference": i.reference, "audit_id": str(i.audit_id),
            "photo_id": str(i.photo_id), "site": {"id": str(i.site.id), "name": i.site.name},
            "category": i.category, "severity": i.severity, "description": i.description,
            "workers_affected": i.workers_affected, "rule_id": i.rule_id,
            "rule_title": i.rule_title, "source": i.source, "status": i.status,
            "decided_at": iso(i.decided_at), "created_at": iso(i.created_at)}


def event_json(e: IncidentEvent) -> dict:
    return {"id": str(e.id), "kind": e.kind, "note": e.note, "user": user_brief(e.user),
            "created_at": iso(e.created_at)}


def action_json(a: CorrectiveAction) -> dict:
    return {"id": str(a.id), "incident_id": str(a.incident_id), "description": a.description,
            "assignee": user_brief(a.assignee), "due_date": iso(a.due_date), "status": a.status,
            "closed_note": a.closed_note, "has_evidence": bool(a.evidence_blob),
            "closed_at": iso(a.closed_at), "created_at": iso(a.created_at)}


def report_json(r: Report) -> dict:
    return {"id": str(r.id), "reference": r.reference, "audit_id": str(r.audit_id),
            "status": r.status, "content": r.content, "has_pdf": bool(r.pdf_blob),
            "approved_at": iso(r.approved_at), "approved_by": str(r.approved_by) if r.approved_by else None,
            "created_at": iso(r.created_at), "updated_at": iso(r.updated_at)}


def policy_json(p: PolicyDocument) -> dict:
    return {"id": str(p.id), "title": p.title, "filename": p.filename, "size_bytes": p.size_bytes,
            "status": p.status, "error": p.error, "created_at": iso(p.created_at)}
