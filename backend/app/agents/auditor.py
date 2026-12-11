"""Runs the Foundry agent `siteguard-auditor` on one photo.

Responses API with agent_reference: Foundry decides which tools to call; function tools run
here (backend), file_search runs inside Foundry. Ends with a safety net: deterministic
checks the agent missed (heat rule, PPE counts) are logged anyway, marked source=rule_check.
"""

from __future__ import annotations

import json
import time
from typing import Any

from sqlalchemy import select

from ..config import get_settings
from ..models import Incident
from ..rules import DEFAULT_RULE, load_rules
from ..tools import execute_tool, run_analyze_image, run_heat_rule
from ..tools.context import JobContext
from ..tools.incidents import log_incident


def user_message(ctx: JobContext) -> str:
    return (
        "Audit this construction-site photo.\n"
        f"photo_id: {ctx.photo.id}\n"
        f"company: {ctx.org.name}\n"
        f"site: {ctx.site.name} ({ctx.site.location or 'location not given'})\n"
        f"capture time (site local time): {ctx.captured_at or 'unknown'}"
    )


def required_incidents(findings: dict, heat: dict | None) -> list[dict]:
    """Incidents the tool outputs make mandatory."""
    out = []
    hazards = findings.get("other_hazards", [])
    overhead = any(k in (h.get("type", "") + " " + h.get("description", "")).lower()
                   for h in hazards for k in ("overhead", "suspended", "load", "crane"))
    n = findings.get("workers_without_helmet", 0)
    if n > 0:
        out.append(dict(category="no_helmet", severity="high" if overhead else "medium",
                        workers_affected=n, description=f"{n} worker(s) without a safety helmet."))
    n = findings.get("workers_without_vest", 0)
    if n > 0:
        out.append(dict(category="no_vest", severity="medium", workers_affected=n,
                        description=f"{n} worker(s) without a high-visibility vest."))
    if heat and heat.get("violation"):
        out.append(dict(category="heat_rule", severity="high",
                        workers_affected=heat.get("workers_visible", 0),
                        description=heat["explanation"]))
    return out


def safety_net(ctx: JobContext) -> None:
    if ctx.findings is None:
        return
    if ctx.heat is None:
        run_heat_rule(ctx, ctx.findings.get("outdoor", True), ctx.findings.get("workers_visible", 0))
    logged = set(ctx.db.scalars(select(Incident.category).where(
        Incident.org_id == ctx.org.id, Incident.photo_id == ctx.photo.id)))
    for req in required_incidents(ctx.findings, ctx.heat):
        if req["category"] not in logged:
            res = log_incident(ctx, rule_id=DEFAULT_RULE[req["category"]], source="rule_check", **req)
            ctx.trace.append({"type": "safety_net", "tool": "log_incident", "args": req,
                              "result": res})


def citations_from(resp: Any) -> list[dict]:
    out, rules = [], load_rules()
    for item in getattr(resp, "output", None) or []:
        if item.type == "file_search_call":
            for r in getattr(item, "results", None) or []:
                text = getattr(r, "text", "") or ""
                out.append({"rule_id": next((k for k in rules if k in text), ""),
                            "file": getattr(r, "filename", ""), "text": text[:600],
                            "score": getattr(r, "score", None), "source": "built_in"})
        elif item.type == "message":
            for part in getattr(item, "content", None) or []:
                for a in getattr(part, "annotations", None) or []:
                    if getattr(a, "type", "") == "file_citation":
                        out.append({"rule_id": "", "file": getattr(a, "filename", ""), "text": "",
                                    "source": "built_in"})
    return out


def run(ctx: JobContext) -> str:
    """Process the photo; returns the agent's reply. Raises on Foundry errors (worker retries)."""
    from ..foundry import openai_client

    s = get_settings()
    oc = openai_client()
    opts: dict[str, Any] = {"include": ["file_search_call.results"],
                            "extra_body": {"agent_reference": {"name": s.auditor_agent,
                                                               "type": "agent_reference"}}}

    def create(**kw):
        try:
            return oc.responses.create(**kw, **opts)
        except Exception as exc:  # noqa: BLE001
            if "include" in opts and "include" in str(exc).lower():
                opts.pop("include")
                return oc.responses.create(**kw, **opts)
            raise

    resp = create(input=user_message(ctx))
    for _ in range(s.max_agent_turns):
        ctx.citations += citations_from(resp)
        for item in resp.output:
            if item.type == "file_search_call":
                ctx.trace.append({"type": "file_search", "query": getattr(item, "queries", None),
                                  "results": [getattr(r, "filename", "") for r in
                                              (getattr(item, "results", None) or [])]})
        calls = [o for o in resp.output if o.type == "function_call"]
        if not calls:
            break
        outputs = []
        for c in calls:
            t0 = time.perf_counter()
            result = execute_tool(c.name, c.arguments, ctx)
            try:
                args = json.loads(c.arguments or "{}")
            except json.JSONDecodeError:
                args = {"raw": c.arguments}
            ctx.trace.append({"type": "function_call", "tool": c.name, "args": args,
                              "result": result, "ms": round((time.perf_counter() - t0) * 1000)})
            outputs.append({"type": "function_call_output", "call_id": c.call_id,
                            "output": json.dumps(result, default=str)})
        resp = create(input=outputs, previous_response_id=resp.id)
    ctx.photo.response_id = resp.id

    if ctx.findings is None:  # the agent never looked at the photo: do it, then apply rules
        run_analyze_image(ctx)
        ctx.trace.append({"type": "safety_net", "tool": "analyze_image"})
    safety_net(ctx)
    return resp.output_text or ""


def dedupe_citations(items: list[dict]) -> list[dict]:
    seen, out = set(), []
    for c in items:
        key = (c.get("rule_id"), c.get("file"))
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out
