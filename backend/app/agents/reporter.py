"""Foundry agent `siteguard-report-writer`: turns an audit's decided incidents into a report
draft (strict JSON). The officer edits and approves; then a PDF is produced."""

from __future__ import annotations

import json

from ..config import get_settings

INSTRUCTIONS = """You write construction-site safety audit reports for a Dubai HSE officer.
You receive JSON with the site, audit, photo summaries and the incidents the officer CONFIRMED.
Write in plain, professional English. A heat_rule incident means possible midday-break
NON-COMPLIANCE (outdoor work during the 12:30-15:00 summer ban window); never describe it as a
worker suffering heat stress or illness. Never identify or describe any person's face, name or
ethnicity. Do not invent incidents, numbers or rules that are not in the input.
- executive_summary: 3-5 sentences: what was audited, how many confirmed issues, the most
  serious risk, overall status.
- key_findings: one line per confirmed incident, with its reference and rule.
- corrective_actions: practical actions with an owner role (e.g. site supervisor) and timing
  (immediately / today / this week). High severity first.
- positive_observations: good practice seen (may be empty).
- overall_risk: low, medium or high."""

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["executive_summary", "key_findings", "corrective_actions",
                 "positive_observations", "overall_risk"],
    "properties": {
        "executive_summary": {"type": "string"},
        "key_findings": {"type": "array", "items": {"type": "string"}},
        "corrective_actions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["action", "owner", "timing"],
            "properties": {"action": {"type": "string"}, "owner": {"type": "string"},
                           "timing": {"type": "string"}}}},
        "positive_observations": {"type": "array", "items": {"type": "string"}},
        "overall_risk": {"type": "string", "enum": ["low", "medium", "high"]},
    },
}


def draft(payload: dict) -> dict:
    from ..foundry import openai_client

    s = get_settings()
    resp = openai_client().responses.create(
        input=json.dumps(payload, default=str),
        extra_body={"agent_reference": {"name": s.reporter_agent, "type": "agent_reference"}},
    )
    data = json.loads(resp.output_text)
    data["response_id"] = resp.id
    return data
