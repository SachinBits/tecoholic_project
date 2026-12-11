"""Microsoft Foundry clients (Entra ID only: az login locally, managed identity in Azure)."""

from __future__ import annotations

import logging
from functools import lru_cache

from .config import get_settings

log = logging.getLogger(__name__)


@lru_cache
def project_client():
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    return AIProjectClient(endpoint=get_settings().foundry_project_endpoint,
                           credential=DefaultAzureCredential())


@lru_cache
def openai_client():
    """OpenAI-compatible client on the project (/openai/v1): Responses, vector stores, files, evals."""
    return project_client().get_openai_client()


def enable_tracing() -> bool:
    """OpenTelemetry → the App Insights resource connected to the project (Foundry > Tracing)."""
    s = get_settings()
    try:
        from azure.ai.projects.telemetry import AIProjectInstrumentor
        from azure.monitor.opentelemetry import configure_azure_monitor

        conn = s.applicationinsights_connection_string or \
            project_client().telemetry.get_application_insights_connection_string()
        configure_azure_monitor(connection_string=conn)
        AIProjectInstrumentor().instrument()
        return True
    except Exception as exc:  # noqa: BLE001
        log.warning("Foundry tracing not enabled: %s", exc)
        return False


def health() -> dict:
    s = get_settings()
    out: dict = {"endpoint": s.foundry_project_endpoint, "model": s.model_deployment}
    try:
        for key, name in (("auditor", s.auditor_agent), ("reporter", s.reporter_agent)):
            out[key] = f"{name} v{project_client().agents.get(name).versions.latest.version}"
        out["ok"] = True
    except Exception as exc:  # noqa: BLE001
        out.update(ok=False, error=str(exc)[:300])
    return out
