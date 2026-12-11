"""Full workflow with a scripted Foundry agent: upload → queue → worker → incidents →
decide → corrective action → report draft (report-writer agent) → approve → PDF."""
from app import worker
from tests.conftest import jpeg_bytes, signup
from tests.fakes import fc
from types import SimpleNamespace as NS

FINDINGS = {"workers_visible": 3, "workers_without_helmet": 1, "workers_without_vest": 0,
            "workers_unclear": 0, "outdoor": True, "scene_description": "Three workers on a slab.",
            "other_hazards": [], "image_quality": "good", "confidence": 0.9}


def script():
    return [
        [fc("analyze_image", {"photo_id": "p"}, "c1")],
        [NS(type="file_search_call", queries=["helmet"], results=[
            NS(filename="dubai_ppe.md", text="## DM-PPE-01 — Safety helmet ...", score=0.9)]),
         fc("check_heat_rule", {"outdoor": True, "workers_visible": 3}, "c2")],
        [fc("log_incident", {"category": "no_helmet", "severity": "medium",
                             "description": "1 worker without helmet", "rule_id": "DM-PPE-01",
                             "workers_affected": 1}, "c3")],
    ]


def run_worker(env):
    while env["queue"].jobs:
        for m in env["queue"].receive():
            assert worker.handle(m.job)


def setup_audit(client, exif="2026:07:14 13:00:00"):
    signup(client)
    site = client.post("/api/sites", json={"name": "Marina Tower", "location": "Dubai Marina"}).json()
    audit = client.post("/api/audits", json={"site_id": site["id"], "title": "Weekly"}).json()
    r = client.post(f"/api/audits/{audit['id']}/photos",
                    files=[("files", ("slab.jpg", jpeg_bytes(exif), "image/jpeg"))])
    assert r.status_code == 200, r.text
    return site, audit, r.json()["photos"][0]


def test_full_workflow(client, env, agent):
    a = agent(script(), FINDINGS)
    site, audit, photo = setup_audit(client)
    assert photo["status"] == "queued" and photo["time_source"] == "exif"
    assert env["queue"].jobs[0]["photo_id"] == photo["id"]
    run_worker(env)

    # Foundry agent called with agent_reference and function outputs chained
    assert a.calls[0]["extra_body"]["agent_reference"]["name"] == "siteguard-auditor"
    assert a.calls[1]["previous_response_id"] == "r1"
    assert a.calls[1]["input"][0]["type"] == "function_call_output"

    full = client.get(f"/api/audits/{audit['id']}").json()
    assert full["status"] == "review"
    p = full["photos"][0]
    assert p["status"] == "done" and p["heat"]["violation"] is True
    assert any(c["rule_id"] == "DM-PPE-01" for c in p["citations"])
    cats = {i["category"]: i for i in full["incidents"]}
    assert set(cats) == {"no_helmet", "heat_rule"}  # heat rule added by the safety net
    assert cats["heat_rule"]["source"] == "rule_check"
    assert cats["no_helmet"]["reference"].startswith("INC-")

    # report blocked while incidents pending
    assert client.post(f"/api/audits/{audit['id']}/report").status_code == 409
    helmet, heat = cats["no_helmet"], cats["heat_rule"]
    assert client.post(f"/api/incidents/{helmet['id']}/decide",
                       json={"decision": "confirm", "severity": "high"}).json()["severity"] == "high"
    client.post(f"/api/incidents/{heat['id']}/decide", json={"decision": "reject",
                                                            "note": "Exempt concrete pour"})

    # corrective action → resolved
    me = client.get("/api/auth/me").json()
    act = client.post(f"/api/incidents/{helmet['id']}/actions",
                      json={"description": "Issue helmet", "assignee_id": me["user"]["id"],
                            "due_date": "2026-12-31"}).json()
    assert client.get("/api/actions?mine=true").json()[0]["id"] == act["id"]
    r = client.post(f"/api/actions/{act['id']}/close", data={"note": "Done"},
                    files={"evidence": ("e.jpg", jpeg_bytes(), "image/jpeg")})
    assert r.status_code == 200 and r.json()["has_evidence"]
    assert client.get(f"/api/incidents/{helmet['id']}").json()["status"] == "resolved"

    # report: Foundry report-writer agent draft → edit → approve → PDF
    rep = client.post(f"/api/audits/{audit['id']}/report").json()
    assert rep["content"]["overall_risk"] == "high"
    rep = client.patch(f"/api/reports/{rep['id']}",
                       json={"content": {"officer_notes": "Toolbox talk held."}}).json()
    assert rep["content"]["officer_notes"] == "Toolbox talk held."
    rep = client.post(f"/api/reports/{rep['id']}/approve").json()
    assert rep["status"] == "approved" and rep["has_pdf"]
    pdf = client.get(f"/api/reports/{rep['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"/api/audits/{audit['id']}").json()["status"] == "reported"

    dash = client.get("/api/dashboard").json()
    assert dash["ai_precision"] == 0.5 and dash["usage"]["photos_used"] == 1


def test_officer_time_overrides_exif(client, env, agent):
    agent(script(), FINDINGS)
    signup(client)
    site = client.post("/api/sites", json={"name": "S"}).json()
    audit = client.post("/api/audits", json={"site_id": site["id"]}).json()
    r = client.post(f"/api/audits/{audit['id']}/photos",
                    files=[("files", ("a.jpg", jpeg_bytes("2026:07:14 13:00:00"), "image/jpeg"))],
                    data={"captured_at": "2026-07-14T16:00"}).json()
    assert r["photos"][0]["time_source"] == "officer"
    run_worker(env)
    full = client.get(f"/api/audits/{audit['id']}").json()
    assert full["photos"][0]["heat"]["violation"] is False
    assert {i["category"] for i in full["incidents"]} == {"no_helmet"}


def test_photo_quota(client, env, agent):
    agent([], FINDINGS)
    signup(client)
    site = client.post("/api/sites", json={"name": "S"}).json()
    audit = client.post("/api/audits", json={"site_id": site["id"]}).json()
    files = [("files", (f"{n}.jpg", jpeg_bytes(), "image/jpeg")) for n in range(21)]
    r = client.post(f"/api/audits/{audit['id']}/photos", files=files)
    assert r.status_code == 402  # quota is 20 in tests


def test_failed_photo_retries_then_fails(client, env, monkeypatch):
    import app.foundry as foundry

    def boom():
        raise RuntimeError("Foundry unavailable")

    monkeypatch.setattr(foundry, "openai_client", boom)
    _, audit, photo = setup_audit(client)
    job = env["queue"].jobs[0]
    assert worker.handle(job) is False  # attempt 1: keep message for retry
    assert worker.handle(job) is False
    assert worker.handle(job) is True  # attempt 3: give up, photo failed
    p = client.get(f"/api/photos/{photo['id']}").json()
    assert p["status"] == "failed" and "Foundry unavailable" in p["error"]
    assert client.get(f"/api/audits/{audit['id']}").json()["status"] == "review"
    assert client.post(f"/api/photos/{photo['id']}/retry").json()["status"] == "queued"


def test_photo_image_is_blurred_copy_and_private(client, env, agent):
    agent(script(), FINDINGS)
    _, audit, photo = setup_audit(client)
    r = client.get(f"/api/photos/{photo['id']}/image")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    from PIL import Image
    import io
    assert not Image.open(io.BytesIO(r.content)).getexif()  # metadata stripped
    client.post("/api/auth/logout")
    assert client.get(f"/api/photos/{photo['id']}/image").status_code == 401
