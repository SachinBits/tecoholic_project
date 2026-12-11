"""Measured accuracy, two ways:

1. Benchmark: eval/run_eval.py runs the vision model on hand-labelled public photos and stores
   precision/recall here (eval_runs).
2. Live, from this company's own reviews: every AI finding the officer confirms is a true
   positive, every one rejected is a false positive, and every issue an officer adds by hand
   (an issue the AI missed) is a false negative. So precision = TP/(TP+FP), recall = TP/(TP+FN).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import Ctx, current
from ..db import get_db
from ..models import EvalRun, Incident
from .common import iso

router = APIRouter(prefix="/api", tags=["accuracy"])
CONFIRMED = ("confirmed", "action_assigned", "resolved")


def _pr(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f = 2 * p * r / (p + r) if p and r else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision": None if p is None else round(p, 3),
            "recall": None if r is None else round(r, 3), "f1": None if f is None else round(f, 3)}


@router.get("/accuracy")
def accuracy(days: int = 90, ctx: Ctx = Depends(current), db: Session = Depends(get_db)):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.execute(select(Incident.category, Incident.source, Incident.status).where(
        Incident.org_id == ctx.org_id, Incident.created_at >= since)).all()
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "pending": 0})
    for cat, source, status in rows:
        c = counts[cat]
        if source == "officer":
            c["fn"] += 1
        elif status == "pending":
            c["pending"] += 1
        elif status == "rejected":
            c["fp"] += 1
        elif status in CONFIRMED:
            c["tp"] += 1
    total = {"tp": 0, "fp": 0, "fn": 0, "pending": 0}
    by_cat = {}
    for cat, c in sorted(counts.items()):
        by_cat[cat] = {**_pr(c["tp"], c["fp"], c["fn"]), "pending": c["pending"]}
        for k in total:
            total[k] += c[k]
    runs = db.scalars(select(EvalRun).order_by(EvalRun.created_at.desc()).limit(5)).all()
    return {
        "live": {"days": days, "overall": {**_pr(total["tp"], total["fp"], total["fn"]),
                                           "pending": total["pending"]},
                 "by_category": by_cat},
        "benchmark": [{"id": str(r.id), "created_at": iso(r.created_at), "model": r.model,
                       "dataset": r.dataset, "n_images": r.n_images, "metrics": r.metrics}
                      for r in runs],
    }
