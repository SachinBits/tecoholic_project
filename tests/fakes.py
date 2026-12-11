"""Test doubles for Azure Blob, Azure Queue and the Foundry Responses API (tests only)."""
import json
from types import SimpleNamespace as NS


class MemoryBlobs:
    def __init__(self):
        self.data = {}

    def put(self, container, name, data, content_type):
        self.data[(container, name)] = data

    def get(self, container, name):
        return self.data[(container, name)]

    def delete(self, container, name):
        self.data.pop((container, name), None)

    def health(self):
        return {"ok": True}


class MemoryQueue:
    def __init__(self):
        self.jobs = []

    def send(self, job, delay_s=0):
        self.jobs.append(job)

    def receive(self, max_messages=4, visibility_s=300):
        out, self.jobs = self.jobs[:max_messages], self.jobs[max_messages:]
        return [NS(job=j) for j in out]

    def done(self, msg):
        pass

    def health(self):
        return {"ok": True}


def fc(name, args, cid):
    return NS(type="function_call", name=name, arguments=json.dumps(args), call_id=cid)


class ScriptedAgent:
    """Plays a scripted Foundry agent conversation; records every request."""

    def __init__(self, script, final_text="Done."):
        self.script, self.final_text, self.calls = list(script), final_text, []

    def create(self, **kw):
        self.calls.append(kw)
        agent = kw.get("extra_body", {}).get("agent_reference", {}).get("name")
        if agent == "siteguard-report-writer":
            return NS(id="rep1", output=[], output_text=json.dumps({
                "executive_summary": "One confirmed issue.", "key_findings": ["INC: helmet"],
                "corrective_actions": [{"action": "Issue helmets", "owner": "Supervisor",
                                        "timing": "Immediately"}],
                "positive_observations": [], "overall_risk": "high"}))
        if self.script:
            step = self.script.pop(0)
            return NS(id=f"r{len(self.calls)}", output=step, output_text="")
        return NS(id=f"r{len(self.calls)}", output=[NS(type="message", content=[])],
                  output_text=self.final_text)
