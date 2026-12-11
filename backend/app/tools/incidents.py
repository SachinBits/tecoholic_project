"""log_incident tool: writes a pending incident for the officer to review."""

from __future__ import annotations

from sqlalchemy import select

from ..models import CATEGORIES, SEVERITIES, Incident, IncidentEvent
from ..rules import DEFAULT_RULE, load_rules
from ..services.common import next_reference
from .context import JobContext


def log_incident(ctx: JobContext, category: str, severity: str, description: str,
                 rule_id: str = "", workers_affected: int = 0, source: str = "agent") -> dict:
    if category not in CATEGORIES:
        category = "other_hazard"
    if severity not in SEVERITIES:
        severity = "medium"
    rules = load_rules()
    rule_title = ""
    if rule_id in rules:
        rule_title = rules[rule_id].title
    elif rule_id and rule_id.startswith("COMPANY:"):
        rule_title = rule_id.removeprefix("COMPANY:")  # a company policy document
    else:
        rule_id = DEFAULT_RULE.get(category, "")
        rule_title = rules[rule_id].title if rule_id in rules else ""

    existing = ctx.db.scalar(select(Incident).where(
        Incident.org_id == ctx.org.id, Incident.photo_id == ctx.photo.id,
        Incident.category == category))
    if existing:  # one incident per category per photo; the agent sometimes repeats calls
        return {"incident_id": existing.reference, "status": existing.status,
                "note": "already logged for this photo"}

    inc = Incident(org_id=ctx.org.id, reference=next_reference(ctx.db, ctx.org.id, "incident"),
                   audit_id=ctx.audit.id, photo_id=ctx.photo.id, site_id=ctx.site.id,
                   category=category, severity=severity, description=description.strip()[:2000],
                   workers_affected=max(0, int(workers_affected or 0)), rule_id=rule_id,
                   rule_title=rule_title[:300], source=source, status="pending")
    ctx.db.add(inc)
    ctx.db.flush()
    ctx.db.add(IncidentEvent(org_id=ctx.org.id, incident_id=inc.id, kind="created",
                             note="Logged by the SiteGuard agent" if source == "agent"
                             else "Added by the SiteGuard rule check"))
    return {"incident_id": inc.reference, "status": "pending", "rule_id": rule_id}
