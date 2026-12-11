"""Creates SiteGuard's assets inside the Foundry project (run by infra/deploy.sh):

1. vector store `siteguard-rules` from data/rules/*.md (built-in rule library, file_search);
2. agent `siteguard-auditor`: 4 function tools + file_search;
3. agent `siteguard-report-writer`: strict JSON output, no tools.

    cd backend && uv run python -m app.agents.setup [--reuse-vector-store]
Writes RULES_VECTOR_STORE_ID to .env.azure.
"""

from __future__ import annotations

import argparse
import re

from ..config import ROOT, get_settings
from ..foundry import openai_client, project_client
from ..rules import RULES_DIR
from ..tools import TOOL_SPECS
from . import reporter

AUDITOR_INSTRUCTIONS = """You are SiteGuard, a construction-site safety copilot for a Dubai HSE officer.
Each request gives you one site photo (photo_id), the company, the site and the local capture time.

Follow these steps in order:
1. Call analyze_image once.
2. Call check_heat_rule with `outdoor` and `workers_visible` from step 1.
3. For each problem found, look up the rule: use file_search on the built-in rule library
   (rule IDs look like DM-PPE-01 or UAE-MIDDAY-BREAK-01) and call search_company_policies
   for the company's own policies.
4. Call log_incident once per problem category:
   - no_helmet if workers_without_helmet > 0 (high if near overhead work, a crane or a
     suspended load, otherwise medium);
   - no_vest if workers_without_vest > 0 (medium; high near moving plant);
   - heat_rule if check_heat_rule returned violation = true (high). Describe it as possible
     midday-break NON-COMPLIANCE (work scheduled during the ban window). Never say or imply
     that a worker has heat stress, heat exhaustion or heat illness: a photo and a clock cannot
     show that;
   - one incident per other hazard from analyze_image, using the closest category.
   Prefer a built-in rule ID; use COMPANY:<document> when only a company policy applies.
   Never log a problem that analyze_image or check_heat_rule did not report. Workers counted
   as unclear are not incidents: mention them so the officer can check.
5. Reply in plain text (no Markdown, no asterisks), 2-4 sentences for the officer: what was found, which rules apply, and that each
   incident needs their confirmation.

Never identify, name or describe the face or ethnicity of any person. Findings are for safety
coaching, not discipline. If the photo is unclear, say so instead of guessing."""


def _no_temperature(model: str) -> bool:
    return model.startswith(("o", "gpt-5"))


def create_rules_vector_store() -> str:
    oc = openai_client()
    vs = oc.vector_stores.create(name="siteguard-rules")
    for path in sorted(RULES_DIR.glob("*.md")):
        with path.open("rb") as fh:
            oc.vector_stores.files.upload_and_poll(vector_store_id=vs.id, file=fh)
        print(f"  uploaded {path.name}")
    return vs.id


def create_agents(vector_store_id: str) -> None:
    from azure.ai.projects.models import (FileSearchTool, FunctionTool, PromptAgentDefinition,
                                          PromptAgentDefinitionTextOptions,
                                          TextResponseFormatJsonSchema)

    s = get_settings()
    temp = {} if _no_temperature(s.model_deployment) else {"temperature": 0.1}
    tools = [FunctionTool(name=t["name"], description=t["description"],
                          parameters=t["parameters"], strict=False) for t in TOOL_SPECS]
    tools.append(FileSearchTool(vector_store_ids=[vector_store_id], max_num_results=4))
    a = project_client().agents.create_version(
        agent_name=s.auditor_agent,
        description="SiteGuard: checks one site photo for PPE, heat-rule and other hazards",
        definition=PromptAgentDefinition(model=s.model_deployment,
                                         instructions=AUDITOR_INSTRUCTIONS, tools=tools, **temp))
    print(f"Agent {a.name} v{a.version}")

    r = project_client().agents.create_version(
        agent_name=s.reporter_agent,
        description="SiteGuard: drafts the audit report from confirmed incidents",
        definition=PromptAgentDefinition(
            model=s.model_deployment, instructions=reporter.INSTRUCTIONS, **temp,
            text=PromptAgentDefinitionTextOptions(format=TextResponseFormatJsonSchema(
                name="audit_report", schema=reporter.SCHEMA, strict=True))))
    print(f"Agent {r.name} v{r.version}")


def write_env(key: str, value: str) -> None:
    path = ROOT / ".env.azure"
    text = path.read_text() if path.exists() else ""
    line = f"{key}={value}"
    if re.search(rf"^{key}=.*$", text, flags=re.M):
        text = re.sub(rf"^{key}=.*$", lambda _: line, text, flags=re.M)
    else:
        text = text.rstrip("\n") + ("\n" if text else "") + line + "\n"
    path.write_text(text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reuse-vector-store", action="store_true")
    args = ap.parse_args()
    s = get_settings()
    if not s.foundry_project_endpoint:
        raise SystemExit("FOUNDRY_PROJECT_ENDPOINT is not set. Run infra/deploy.sh first.")
    vs_id = s.rules_vector_store_id if args.reuse_vector_store else ""
    if not vs_id:
        print("Creating the built-in rules vector store ...")
        vs_id = create_rules_vector_store()
        write_env("RULES_VECTOR_STORE_ID", vs_id)
    print(f"Vector store {vs_id}")
    create_agents(vs_id)


if __name__ == "__main__":
    main()
