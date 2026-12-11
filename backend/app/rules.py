"""Local view of the rule library in data/rules.

In Foundry mode the agent retrieves rules with `file_search` (vector store). This module
is the mock-mode fallback, and it also lets the UI show the full text of a cited rule ID.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from .config import ROOT

RULES_DIR = ROOT / "data" / "rules"
_ID = re.compile(r"^##\s+([A-Z]+(?:-[A-Z]+)*-\d+)\s+[—-]\s+(.*)$")


@dataclass
class Rule:
    rule_id: str
    title: str
    text: str
    source_file: str


@lru_cache
def load_rules() -> dict[str, Rule]:
    rules: dict[str, Rule] = {}
    for path in sorted(RULES_DIR.glob("*.md")):
        current = None
        for line in path.read_text().splitlines():
            m = _ID.match(line)
            if m:
                current = Rule(m.group(1), m.group(2).strip(), "", path.name)
                rules[current.rule_id] = current
            elif line.startswith("#"):
                current = None
            elif current is not None:
                current.text = (current.text + " " + line.strip()).strip()
    return rules


def search(query: str, k: int = 3) -> list[Rule]:
    words = {w for w in re.findall(r"[a-z]+", query.lower()) if len(w) > 2}
    scored = []
    for r in load_rules().values():
        hay = (r.title + " " + r.text).lower()
        score = sum(hay.count(w) for w in words)
        if score:
            scored.append((score, r))
    scored.sort(key=lambda x: -x[0])
    return [r for _, r in scored[:k]]


# Which rule a given incident category breaks (used by the mock run and as a fallback
# when the model forgets to cite).
DEFAULT_RULE = {
    "no_helmet": "DM-PPE-01",
    "no_vest": "DM-PPE-02",
    "heat_rule": "UAE-MIDDAY-BREAK-01",
    "work_at_height": "DM-HEIGHT-01",
    "excavation": "DM-EXCAV-01",
    "scaffold": "DM-SCAFF-01",
    "other_hazard": "DM-HOUSE-01",
}
