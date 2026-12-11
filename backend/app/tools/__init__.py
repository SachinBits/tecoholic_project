"""Custom function tools of the Foundry agent `siteguard-auditor`, and their dispatcher.
Foundry decides when to call them; the worker runs them for one tenant (JobContext)."""

from __future__ import annotations

import json
from typing import Any

from ..models import CATEGORIES, SEVERITIES
from ..services.storage import PHOTOS, blobs
from .context import JobContext
from .heat_rule import check_heat_rule
from .incidents import log_incident
from .policies import search_company_policies

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "analyze_image",
        "description": "Analyse the privacy-filtered site photo with the vision model. Returns "
                       "counts of workers, workers without helmet or vest, whether the scene is "
                       "outdoors, and other visible hazards. Call this first, once.",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {"photo_id": {"type": "string"}}, "required": ["photo_id"]},
    },
    {
        "name": "check_heat_rule",
        "description": "Check the UAE midday-break rule (no outdoor work 12:30-15:00, "
                       "15 Jun-15 Sep) for this photo. Deterministic.",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {"outdoor": {"type": "boolean"},
                                      "workers_visible": {"type": "integer"}},
                       "required": ["outdoor", "workers_visible"]},
    },
    {
        "name": "search_company_policies",
        "description": "Search the customer company's own HSE policy documents. Use it for each "
                       "problem found, in addition to the built-in rule library (file_search).",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {"query": {"type": "string"}}, "required": ["query"]},
    },
    {
        "name": "log_incident",
        "description": "Log ONE safety incident (status pending, the officer confirms it). Call "
                       "once per category. rule_id is a built-in rule ID such as DM-PPE-01, or "
                       "COMPANY:<document> for a company policy.",
        "parameters": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "category": {"type": "string", "enum": list(CATEGORIES)},
                "severity": {"type": "string", "enum": list(SEVERITIES)},
                "description": {"type": "string", "description": "What is wrong and where in "
                                "the photo, without identifying any person"},
                "rule_id": {"type": "string"},
                "workers_affected": {"type": "integer"},
            },
            "required": ["category", "severity", "description", "rule_id", "workers_affected"],
        },
    },
]


def run_analyze_image(ctx: JobContext) -> dict:
    if ctx.findings is None:  # once per photo, whatever the agent asks
        from .analyze_image import analyze_jpeg

        ctx.findings = analyze_jpeg(blobs().get(PHOTOS, ctx.photo.blob_name))
    return ctx.findings


def run_heat_rule(ctx: JobContext, outdoor: bool, workers_visible: int) -> dict:
    # The photo's recorded time is the source of truth, never the model's copy of it.
    ctx.heat = check_heat_rule(ctx.captured_at, bool(outdoor), int(workers_visible or 0))
    return ctx.heat


def execute_tool(name: str, raw_args: str | dict, ctx: JobContext) -> dict:
    try:
        args = json.loads(raw_args or "{}") if isinstance(raw_args, str) else dict(raw_args or {})
        if name == "analyze_image":
            return run_analyze_image(ctx)
        if name == "check_heat_rule":
            return run_heat_rule(ctx, args.get("outdoor", True), args.get("workers_visible", 0))
        if name == "search_company_policies":
            return search_company_policies(ctx, str(args.get("query", "")))
        if name == "log_incident":
            allowed = ("category", "severity", "description", "rule_id", "workers_affected")
            return log_incident(ctx, **{k: v for k, v in args.items() if k in allowed})
        return {"error": f"unknown tool {name}"}
    except Exception as exc:  # noqa: BLE001 - the agent sees the error and can recover
        return {"error": f"{type(exc).__name__}: {exc}"[:500]}
