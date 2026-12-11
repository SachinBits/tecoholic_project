"""search_company_policies tool: searches ONLY this company's Foundry vector store."""

from __future__ import annotations

from .context import JobContext


def search_company_policies(ctx: JobContext, query: str) -> dict:
    vs_id = ctx.org.policy_vector_store_id
    if not vs_id:
        return {"results": [], "note": "This company has not uploaded any policy documents."}
    from ..foundry import openai_client

    page = openai_client().vector_stores.search(vector_store_id=vs_id, query=query[:500],
                                                max_num_results=3)
    results = []
    for r in page.data:
        text = " ".join(getattr(c, "text", "") for c in (r.content or []))[:1200]
        results.append({"document": r.filename, "score": round(r.score or 0, 3), "text": text})
        ctx.citations.append({"rule_id": f"COMPANY:{r.filename}", "file": r.filename,
                              "text": text[:600], "score": r.score, "source": "company"})
    return {"results": results,
            "how_to_cite": "Use rule_id 'COMPANY:<document>' in log_incident for these."}
