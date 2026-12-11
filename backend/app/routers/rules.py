"""Built-in rule library + the company's own policy documents (own Foundry vector store)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import Ctx, current, require
from ..db import get_db
from ..models import PolicyDocument
from ..rules import load_rules
from ..services import policies
from ..services.common import log_activity
from ..services.storage import POLICIES, blobs
from .common import owned, policy_json

router = APIRouter(prefix="/api", tags=["rules"])
MAX_DOC_MB = 20


@router.get("/rules")
def built_in_rules(ctx: Ctx = Depends(current)):
    return [{"rule_id": r.rule_id, "title": r.title, "text": r.text, "source_file": r.source_file}
            for r in load_rules().values()]


@router.get("/policies")
def list_policies(ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    rows = db.scalars(select(PolicyDocument).where(PolicyDocument.org_id == ctx.org_id)
                      .order_by(PolicyDocument.created_at.desc())).all()
    return [policy_json(p) for p in rows]


@router.post("/policies")
async def upload_policy(file: UploadFile = File(...), title: str = Form(""),
                        ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    name = Path(file.filename or "policy.txt").name
    ext = Path(name).suffix.lower()
    if ext not in policies.ALLOWED:
        raise HTTPException(415, "Upload a PDF, Word (.docx), Markdown or text file")
    data = await file.read()
    if not data or len(data) > MAX_DOC_MB * 1024 * 1024:
        raise HTTPException(413, f"File is empty or larger than {MAX_DOC_MB} MB")
    doc = PolicyDocument(org_id=ctx.org_id, title=(title or Path(name).stem)[:300], filename=name,
                         blob_name="", size_bytes=len(data), uploaded_by=ctx.user.id)
    db.add(doc)
    db.flush()
    doc.blob_name = f"{ctx.org_id}/{doc.id}{ext}"
    blobs().put(POLICIES, doc.blob_name, data, policies.ALLOWED[ext])
    policies.index_document(db, ctx.org, doc, data)  # waits for Foundry indexing
    log_activity(db, ctx.org_id, ctx.user.id, "policy.uploaded", name, {"status": doc.status})
    db.commit()
    return policy_json(doc)


@router.delete("/policies/{doc_id}")
def delete_policy(doc_id: str, ctx: Ctx = Depends(require("admin")), db: Session = Depends(get_db)):
    doc = owned(db, PolicyDocument, doc_id, ctx)
    try:
        policies.remove_document(ctx.org, doc)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Could not remove the document from Foundry: {exc}") from exc
    try:
        blobs().delete(POLICIES, doc.blob_name)
    except Exception:  # noqa: BLE001
        pass
    log_activity(db, ctx.org_id, ctx.user.id, "policy.deleted", doc.filename)
    db.delete(doc)
    db.commit()
    return {"ok": True}
