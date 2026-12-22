"""
A workflow in core 2.0's syntax through the routes the frontend already
calls (dev_plan/142; core's D69, D71): ``/api/workflow/sync`` and ``/api/run``
with ``core: "2.0"`` go to core 2.0 through the adapter, and answer in the
shape the frontend reads; the run's ref reads back through ``/api/data``.
Without ``core``, every call is 1.x's, as before.

Core's table-tools (its 2.0 syntax), with its tools, core's.
"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

examples = pytest.importorskip("simple_steps_core.examples")

from SIMPLE_STEPS.main import app  # noqa: E402



def _steps(doc):
    return [{"id": s["name"], "name": s["name"], "formula": "=" + s["expression"]} for s in doc["steps"]]


@pytest.fixture
def client(monkeypatch):
    # table-tools' tools are core's (the app's basic_tools copy went, 2026-12-22)
    from SIMPLE_STEPS import core2
    monkeypatch.setattr(core2, "_tools", lambda: list(examples.get("table-tools").tools))
    return TestClient(app)


def test_sync_in_core_2_answers_every_step_s_state(client):
    key = f"tt-{uuid.uuid4().hex[:6]}"
    steps = _steps(examples.saved("table-tools"))
    r = client.post("/api/workflow/sync", json={"workflow_key": key, "workflow_steps": steps,
                                                "core": "2.0"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["engine"] == "2.0" and list(body["steps"]) == [s["name"] for s in steps]
    assert {v["status"] for v in body["steps"].values()} <= {"staged", "completed"}


def test_run_in_core_2_answers_a_ref_the_data_route_reads(client):
    key = f"tt-{uuid.uuid4().hex[:6]}"
    steps = _steps(examples.saved("table-tools"))
    r = client.post("/api/run", json={"step_id": "checked", "workflow_key": key,
                                      "workflow_steps": steps, "core": "2.0"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "success" and body["metrics"]["engine"] == "2.0"
    assert body["metrics"]["columns"] == ["checked"] and body["metrics"]["rows"] == 6
    assert body["metrics"]["also_ran"] == ["numbers"]
    data = client.get(f"/api/data/{body['output_ref_id']}")
    assert data.status_code == 200, data.text
    assert [c["value"] for c in data.json() if c["column_id"] == "checked"] == [1, 2, -1, 4, 5, -1]


def test_a_step_core_can_t_run_is_a_400_saying_why(client):
    key = f"tt-{uuid.uuid4().hex[:6]}"
    steps = _steps(examples.saved("table-tools"))
    steps.append({"id": "typo", "name": "typo", "formula": '=to_uper[mod.map()](wf["numbers"])'})
    r = client.post("/api/run", json={"step_id": "typo", "workflow_key": key,
                                      "workflow_steps": steps, "core": "2.0"})
    assert r.status_code == 400 and "no tool 'to_uper'" in r.json()["detail"]


def test_without_core_a_sync_is_1_x_s_as_before(client):
    key = f"ws-{uuid.uuid4().hex[:6]}"
    r = client.post("/api/workflow/sync", json={"workflow_key": key, "workflow_steps": [
        {"id": "a", "name": "numbers", "formula": "=make_range[mod.source()](n=3)"}]})
    assert r.status_code == 200, r.text
    assert "engine" not in r.json()


def test_the_step_editor_reads_and_writes_through_core(client):
    """dev_plan/144 E1, E2: the parts of a step as core reads them, and an
    edit of one part written back in core's form and checked where it stands."""
    key = f"tt-{uuid.uuid4().hex[:6]}"
    client.post("/api/workflow/sync", json={"workflow_key": key, "core": "2.0",
                                            "workflow_steps": _steps(examples.saved("table-tools"))})
    read = client.post("/api/v2/expression", json={
        "workflow_key": key, "step": "checked",
        "text": 'sometimes_fails[mod.map(),mod.try_except(default=-1)]( wf["numbers"] )'}).json()
    assert read["written"] == 'sometimes_fails[mod.map(), mod.try_except(default=-1)](wf["numbers"])'
    assert [m["word"] for m in read["modifiers"]] == ["map", "try_except"]
    assert read["arguments"][0]["pick"] == {"step": "numbers", "columns": None, "rows": "each"}
    assert [c["class"] for c in read["classes"]] == ["calls", "run", "output"]
    assert read["status"]["word"] in {"staged", "completed"}

    parts = {**read, "modifiers": read["modifiers"][:1]}          # drop the try_except
    wrote = client.post("/api/v2/expression", json={"workflow_key": key, "step": "checked",
                                                    "parts": parts}).json()
    assert wrote["written"] == 'sometimes_fails[mod.map()](wf["numbers"])'
    assert wrote["canonical"] == 'sometimes_fails[mod.calls.each_row(), mod.output.place("row")](n=wf["numbers"]["n"])'

    refused = client.post("/api/v2/expression", json={"text": "sometimes_fails(1)"}).json()
    assert refused["refused"]["message"].startswith("a step has brackets")
