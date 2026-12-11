"""Vision tool: sends a privacy-filtered photo to the Foundry model deployment and gets
structured PPE findings back (JSON schema, strict)."""

from __future__ import annotations

import base64
import json
import time

from ..config import get_settings

PROMPT = """You are a construction-site safety inspector in Dubai reviewing ONE photo.
Faces in the photo have been blurred on purpose; never try to identify anyone.

Count only people who are clearly workers on or near the site.
- A helmet means a hard hat on the head (not held in a hand, not a cap or a ghutra alone).
- A vest means a high-visibility vest or hi-vis jacket worn on the body.
- If you cannot see whether a person wears a helmet or vest (cut off, too small,
  facing away so the item cannot be judged), count them in `workers_unclear`, not as missing.
- `outdoor` is true when work is in open air or direct sun; false when inside a building,
  under full roof or clearly shaded.
- List other visible hazards (work at height without harness or guardrail, open trench edge,
  unsecured scaffold, missing gloves or eye protection when grinding or welding,
  housekeeping, unguarded machinery). Do not invent hazards you cannot see.
- `confidence` is your overall confidence (0-1) in the helmet and vest counts.
Be conservative: a missed hazard is a safety risk, but a false accusation damages trust."""

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "workers_visible", "workers_without_helmet", "workers_without_vest", "workers_unclear",
        "outdoor", "scene_description", "other_hazards", "image_quality", "confidence",
    ],
    "properties": {
        "workers_visible": {"type": "integer"},
        "workers_without_helmet": {"type": "integer"},
        "workers_without_vest": {"type": "integer"},
        "workers_unclear": {"type": "integer"},
        "outdoor": {"type": "boolean"},
        "scene_description": {"type": "string"},
        "other_hazards": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["type", "description", "severity"],
                "properties": {
                    "type": {"type": "string"},
                    "description": {"type": "string"},
                    "severity": {"type": "string", "enum": ["low", "medium", "high"]},
                },
            },
        },
        "image_quality": {"type": "string", "enum": ["good", "fair", "poor"]},
        "confidence": {"type": "number"},
    },
}


def analyze_jpeg(jpeg: bytes) -> dict:
    """Call the vision model directly (used by the agent tool and by the evaluation)."""
    from ..foundry import openai_client

    s = get_settings()
    data_url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()
    extra = {} if s.model_deployment.startswith(("o", "gpt-5")) else {"temperature": 0}
    t0 = time.perf_counter()
    resp = openai_client().responses.create(
        model=s.model_deployment,
        input=[{
            "role": "user",
            "content": [
                {"type": "input_text", "text": PROMPT},
                {"type": "input_image", "image_url": data_url, "detail": "high"},
            ],
        }],
        text={"format": {"type": "json_schema", "name": "ppe_findings",
                         "schema": SCHEMA, "strict": True}},
        **extra,  # reasoning models reject temperature
    )
    findings = json.loads(resp.output_text)
    findings["_latency_s"] = round(time.perf_counter() - t0, 2)
    usage = getattr(resp, "usage", None)
    if usage is not None:
        findings["_tokens"] = getattr(usage, "total_tokens", None)
    return sanitize(findings)


def sanitize(f: dict) -> dict:
    """Keep counts consistent whatever the model returned."""
    n = max(0, int(f.get("workers_visible", 0)))
    f["workers_visible"] = n
    for k in ("workers_without_helmet", "workers_without_vest", "workers_unclear"):
        f[k] = min(n, max(0, int(f.get(k, 0))))
    f["confidence"] = min(1.0, max(0.0, float(f.get("confidence", 0))))
    return f
