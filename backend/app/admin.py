"""Admin commands (run from backend/):

    uv run python -m app.admin reindex-policies   re-upload every company's policy documents
                                                  to Foundry (after restoring into a new lab)
    uv run python -m app.admin requeue-pending    re-queue photos left queued/processing
"""

from __future__ import annotations

import sys

from sqlalchemy import select

from .config import require_configured
from .db import session_factory
from .models import Org, Photo, PolicyDocument
from .services.policies import index_document
from .services.storage import POLICIES, blobs, queue


def reindex_policies() -> None:
    db = session_factory()()
    orgs = {o.id: o for o in db.scalars(select(Org))}
    for o in orgs.values():
        o.policy_vector_store_id = None  # stores from the old Foundry project are gone
    db.commit()
    for doc in db.scalars(select(PolicyDocument)).all():
        org = orgs[doc.org_id]
        index_document(db, org, doc, blobs().get(POLICIES, doc.blob_name))
        db.commit()
        print(f"{org.name}: {doc.filename} → {doc.status}")


def requeue_pending() -> None:
    db = session_factory()()
    for p in db.scalars(select(Photo).where(Photo.status.in_(("queued", "processing")))).all():
        p.status = "queued"
        db.commit()
        queue().send({"photo_id": str(p.id), "org_id": str(p.org_id)})
        print(f"queued {p.id}")


if __name__ == "__main__":
    require_configured()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"reindex-policies": reindex_policies, "requeue-pending": requeue_pending}.get(
        cmd, lambda: sys.exit(__doc__))()
