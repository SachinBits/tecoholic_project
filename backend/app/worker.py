"""Queue worker (Container App `siteguard-worker`): one message = one photo.

    uv run python -m app.worker        (from backend/)

Each job runs the Foundry auditor agent for that photo inside one DB transaction. Failures
are retried up to MAX_ATTEMPTS with back-off; then the photo is marked failed and the
officer can retry it from the UI.
"""

from __future__ import annotations

import logging
import signal
import time
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .agents import auditor
from .config import require_configured
from .db import session_factory
from .models import Audit, Org, Photo
from .services.storage import queue
from .tools.context import JobContext

log = logging.getLogger("siteguard.worker")
MAX_ATTEMPTS = 3
_stop = False


def process_photo(db: Session, photo_id: uuid.UUID) -> str:
    """Returns the final photo status. Exceptions mean: retry later."""
    photo = db.get(Photo, photo_id, with_for_update=True)
    if photo is None or photo.status == "done":
        return "skipped"
    audit = db.get(Audit, photo.audit_id)
    ctx = JobContext(db=db, org=db.get(Org, photo.org_id), site=audit.site, audit=audit,
                     photo=photo)
    photo.status, photo.attempts, photo.error = "processing", photo.attempts + 1, None
    db.commit()

    t0 = time.perf_counter()
    reply = auditor.run(ctx)
    photo.findings = ctx.findings
    photo.heat = ctx.heat
    photo.citations = auditor.dedupe_citations(ctx.citations)
    photo.trace = ctx.trace
    photo.agent_reply = reply
    photo.duration_s = round(time.perf_counter() - t0, 2)
    photo.status = "done"
    db.flush()
    refresh_audit_status(db, audit)
    db.commit()
    return "done"


def refresh_audit_status(db: Session, audit: Audit) -> None:
    if audit.status == "reported":
        return
    open_photos = db.scalar(select(func.count()).select_from(Photo).where(
        Photo.audit_id == audit.id, Photo.status.in_(("queued", "processing"))))
    audit.status = "processing" if open_photos else "review"


def fail_photo(db: Session, photo_id: uuid.UUID, error: str, final: bool) -> None:
    db.rollback()
    photo = db.get(Photo, photo_id)
    if photo is None:
        return
    photo.error = error[:2000]
    photo.status = "failed" if final else "queued"
    if final:
        refresh_audit_status(db, db.get(Audit, photo.audit_id))
    db.commit()


def handle(job: dict) -> bool:
    """True = remove the message from the queue."""
    photo_id = uuid.UUID(job["photo_id"])
    db = session_factory()()
    try:
        status = process_photo(db, photo_id)
        log.info("photo %s %s", photo_id, status)
        return True
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        p = db.get(Photo, photo_id)
        attempts = p.attempts if p else MAX_ATTEMPTS
        final = attempts >= MAX_ATTEMPTS
        log.exception("photo %s failed (attempt %s)", photo_id, attempts)
        fail_photo(db, photo_id, f"{type(exc).__name__}: {exc}", final)
        return final
    finally:
        db.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    require_configured()
    from .foundry import enable_tracing

    enable_tracing()
    q = queue()
    q.ensure()

    def stop(*_):
        global _stop
        _stop = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    log.info("SiteGuard worker started")
    idle = 1.0
    while not _stop:
        msgs = q.receive(max_messages=4, visibility_s=180)
        if not msgs:
            time.sleep(idle)
            idle = min(idle * 2, 10)
            continue
        idle = 1.0
        for m in msgs:
            if handle(m.job):
                q.done(m)
            # else: message becomes visible again after the visibility timeout (back-off)


if __name__ == "__main__":
    main()
