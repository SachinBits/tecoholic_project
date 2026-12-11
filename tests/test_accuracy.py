"""Measured accuracy: officer decisions + officer-added (missed) incidents → precision/recall."""
from app.models import EvalRun
from tests.conftest import signup
from tests.test_workflow import FINDINGS, run_worker, script, setup_audit


def test_live_precision_recall_and_missed_issue(client, env, agent):
    agent(script(), FINDINGS)
    _, audit, photo = setup_audit(client)  # July 13:00 → helmet (agent) + heat (rule check)
    run_worker(env)
    incs = {i["category"]: i for i in client.get(f"/api/audits/{audit['id']}").json()["incidents"]}
    client.post(f"/api/incidents/{incs['no_helmet']['id']}/decide", json={"decision": "confirm"})
    client.post(f"/api/incidents/{incs['heat_rule']['id']}/decide", json={"decision": "reject"})
    # officer adds a missed vest issue
    r = client.post(f"/api/photos/{photo['id']}/incidents",
                    json={"category": "no_vest", "severity": "medium",
                          "description": "Worker at the back has no vest"})
    assert r.status_code == 200 and r.json()["source"] == "officer"
    assert r.json()["status"] == "confirmed" and r.json()["rule_id"] == "DM-PPE-02"
    # an officer-added incident cannot be "rejected" as an AI finding
    assert client.post(f"/api/incidents/{r.json()['id']}/decide",
                       json={"decision": "reject"}).status_code == 409

    acc = client.get("/api/accuracy").json()["live"]
    assert acc["overall"]["tp"] == 1 and acc["overall"]["fp"] == 1 and acc["overall"]["fn"] == 1
    assert acc["overall"]["precision"] == 0.5 and acc["overall"]["recall"] == 0.5
    assert acc["by_category"]["no_vest"]["recall"] == 0.0


def test_benchmark_runs_are_listed(client):
    from app.db import session_factory
    with session_factory()() as db:
        db.add(EvalRun(model="gpt-5.2", dataset="test set", n_images=40,
                       metrics={"helmet": {"precision": 0.9, "recall": 0.8}}))
        db.commit()
    signup(client)
    bench = client.get("/api/accuracy").json()["benchmark"]
    assert bench[0]["n_images"] == 40 and bench[0]["metrics"]["helmet"]["recall"] == 0.8


def test_heat_flag_is_scoped_to_schedule_compliance():
    from app.tools.heat_rule import check_heat_rule
    r = check_heat_rule("2026-07-14T13:00", True, 3)
    assert r["violation"] and "not evidence of heat stress" in r["explanation"]
    assert "does not measure or prove heat stress" in r["scope"]
