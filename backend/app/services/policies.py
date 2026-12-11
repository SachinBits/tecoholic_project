"""Company policy documents → the company's own Foundry vector store (one per tenant)."""

from __future__ import annotations

import io

from sqlalchemy.orm import Session

from ..models import Org, PolicyDocument

ALLOWED = {".pdf": "application/pdf", ".md": "text/markdown", ".txt": "text/plain",
           ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def ensure_vector_store(db: Session, org: Org) -> str:
    from ..foundry import openai_client

    if not org.policy_vector_store_id:
        vs = openai_client().vector_stores.create(name=f"siteguard-org-{org.id}",
                                                  metadata={"org_id": str(org.id)})
        org.policy_vector_store_id = vs.id
        db.flush()
    return org.policy_vector_store_id


def index_document(db: Session, org: Org, doc: PolicyDocument, data: bytes) -> None:
    """Upload to Foundry and wait for indexing. Sets doc.status ready/failed."""
    from ..foundry import openai_client

    try:
        vs_id = ensure_vector_store(db, org)
        f = io.BytesIO(data)
        f.name = doc.filename
        res = openai_client().vector_stores.files.upload_and_poll(vector_store_id=vs_id, file=f)
        doc.foundry_file_id = res.id
        doc.status = "ready" if res.status == "completed" else "failed"
        doc.error = None if res.status == "completed" else str(getattr(res, "last_error", ""))
    except Exception as exc:  # noqa: BLE001
        doc.status, doc.error = "failed", f"{type(exc).__name__}: {exc}"[:1000]


def remove_document(org: Org, doc: PolicyDocument) -> None:
    from ..foundry import openai_client

    if org.policy_vector_store_id and doc.foundry_file_id:
        oc = openai_client()
        try:
            oc.vector_stores.files.delete(file_id=doc.foundry_file_id,
                                          vector_store_id=org.policy_vector_store_id)
        finally:
            try:
                oc.files.delete(doc.foundry_file_id)
            except Exception:  # noqa: BLE001
                pass
