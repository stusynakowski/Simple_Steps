"""
The server owns the workflow (dev_plan/142 A1).

TEST-WF-01 · REQ-WF-001: edits apply to the document all or none.
TEST-WF-02 · REQ-WF-002: a step is addressed by its id; a rename keeps it, and its group.
TEST-WF-03 · REQ-WF-003: open, edit and read back through the API; core's state follows.
TEST-WF-04 · REQ-WF-004: a run of a workflow the server owns needs only its key and the step.
TEST-WF-05 · REQ-WF-005: which steps are in a group is core's answer after the edit.
TEST-WF-06 · REQ-WF-006: a save writes the server's workflow to the file the UI's save wrote.
"""
from __future__ import annotations

import uuid

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from SIMPLE_STEPS import workflow_doc as wd
from SIMPLE_STEPS.decorators import simple_step_tool
from SIMPLE_STEPS.main import app


@simple_step_tool(id="ws_nums", operation_type="source")
def ws_nums() -> pd.DataFrame:
    return pd.DataFrame({"n": [1, 2, 3]})


@simple_step_tool(id="ws_double")
def ws_double(n: int) -> int:
    return n * 2


def _step(sid, label, formula=""):
    return {"step_id": sid, "label": label, "formula": formula}


def _doc():
    d = wd.new("k")
    return wd.apply(d, [
        {"op": "step.add", "step": _step("a", "nums", "=ws_nums[mod.source()]()")},
        {"op": "step.add", "step": _step("b", "dbl", '=ws_double[mod.map()](wf["nums"])')},
    ])


# ── TEST-WF-01 · REQ-WF-001 ──────────────────────────────────────────────────

def test_edits_apply_all_or_none():
    """REQ-WF-001: one edit that can't apply leaves the document as it was."""
    d = _doc()
    with pytest.raises(wd.EditError, match="no step with id 'zz'"):
        wd.apply(d, [{"op": "step.set", "id": "a", "label": "renamed"},
                     {"op": "step.remove", "id": "zz"}])
    assert [s["label"] for s in d["steps"]] == ["nums", "dbl"]


def test_unknown_edit_names_the_edits():
    """REQ-WF-001: an unknown edit is refused, naming the ones there are."""
    with pytest.raises(wd.EditError, match="step.add"):
        wd.apply(_doc(), [{"op": "step.explode"}])


def test_move_and_remove():
    """REQ-WF-001: move by index; remove takes the step out of its group too."""
    d = wd.apply(_doc(), [{"op": "step.add", "index": 1, "step": _step("c", "mid")},
                          {"op": "group.set", "name": "g", "steps": ["c", "b"]}])
    assert [s["step_id"] for s in d["steps"]] == ["a", "c", "b"]
    assert d["groups"] == [{"name": "g", "steps": ["c", "b"]}]
    d = wd.apply(d, [{"op": "step.move", "id": "a", "index": 2}, {"op": "step.remove", "id": "c"}])
    assert [s["step_id"] for s in d["steps"]] == ["b", "a"]
    assert d["groups"] == [{"name": "g", "steps": ["b"]}]


def test_duplicate_label_refused():
    """REQ-WF-001: two steps can't share a name (core names steps by it)."""
    with pytest.raises(wd.EditError, match="already called 'nums'"):
        wd.apply(_doc(), [{"op": "step.set", "id": "b", "label": "nums"}])


def test_meta_merges_and_none_removes():
    """REQ-WF-001: meta changes merge; a key set to None is removed."""
    d = wd.apply(_doc(), [{"op": "step.set", "id": "a", "meta": {"notes": "x", "step_color": "#fff"}}])
    d = wd.apply(d, [{"op": "step.set", "id": "a", "meta": {"notes": None}}])
    assert d["steps"][0]["meta"] == {"step_color": "#fff"}


# ── TEST-WF-02 · REQ-WF-002 ──────────────────────────────────────────────────

def test_rename_keeps_group_and_tells_core_the_new_name():
    """REQ-WF-002: groups hold ids, so a rename keeps membership; core is told names."""
    d = wd.apply(_doc(), [{"op": "group.set", "name": "g", "steps": ["a", "b"]},
                          {"op": "step.set", "id": "a", "label": "numbers"}])
    assert d["groups"][0]["steps"] == ["a", "b"]
    assert wd.groups_decl(d) == [{"name": "g", "steps": ["numbers", "dbl"]}]
    assert [s["name"] for s in wd.steps_decl(d)] == ["numbers", "dbl"]


def test_a_step_is_in_one_group():
    """REQ-WF-002: a step already in one group can't join another."""
    d = wd.apply(_doc(), [{"op": "group.set", "name": "g", "steps": ["a"]}])
    with pytest.raises(wd.EditError, match="already in a group"):
        wd.apply(d, [{"op": "group.set", "name": "h", "steps": ["a", "b"]}])


# ── the API ──────────────────────────────────────────────────────────────────

@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def key():
    return f"ws-{uuid.uuid4().hex[:8]}"


def _edit(client, key, *edits, status=200):
    r = client.post("/api/workflow/edit", json={"workflow_key": key, "edits": list(edits)})
    assert r.status_code == status, r.json()
    return r.json()


# ── TEST-WF-03 · REQ-WF-003 ──────────────────────────────────────────────────

def test_open_edit_and_read_back(client, key):
    """REQ-WF-003: the server's answer is the workflow; core's states follow each edit."""
    r = client.post("/api/workflow/open", json={"workflow_key": key})
    assert r.status_code == 200
    v0 = r.json()["version"]
    snap = _edit(client, key,
                 {"op": "step.add", "step": _step("a", "nums", "=ws_nums[mod.source()]()")},
                 {"op": "step.add", "step": _step("b", "dbl", '=ws_double[mod.map()](wf["nums"])')})
    assert snap["version"] == v0 + 1
    assert [s["label"] for s in snap["workflow"]["steps"]] == ["nums", "dbl"]
    assert snap["steps"]["dbl"]["status"] == "staged"
    again = client.get("/api/workflow", params={"workflow_key": key}).json()
    assert again["workflow"] == snap["workflow"] and again["version"] == snap["version"]


def test_refused_edit_changes_nothing(client, key):
    """REQ-WF-003: a refused edit is a 400 with why; the version doesn't move."""
    client.post("/api/workflow/open", json={"workflow_key": key})
    before = client.get("/api/workflow", params={"workflow_key": key}).json()
    r = client.post("/api/workflow/edit", json={"workflow_key": key,
                                                "edits": [{"op": "step.remove", "id": "nope"}]})
    assert r.status_code == 400 and "no step with id" in r.json()["detail"]
    assert client.get("/api/workflow", params={"workflow_key": key}).json() == before


def test_no_edits_keep_the_version(client, key):
    """REQ-WF-003: an edit call with nothing in it answers the state, same version."""
    v = client.post("/api/workflow/open", json={"workflow_key": key}).json()["version"]
    assert _edit(client, key)["version"] == v


def test_edit_before_open_is_refused(client, key):
    """REQ-WF-003: a workflow is opened before it's edited."""
    r = client.post("/api/workflow/edit", json={"workflow_key": key,
                                                "edits": [{"op": "workflow.set", "name": "x"}]})
    assert r.status_code == 400 and "isn't open" in r.json()["detail"]
    assert client.get("/api/workflow", params={"workflow_key": key}).status_code == 404


# ── TEST-WF-04 · REQ-WF-004 ──────────────────────────────────────────────────

def test_run_needs_only_the_key(client, key):
    """REQ-WF-004: /api/run with the key and a step id runs the server's workflow,
    upstream first; a rename afterwards keeps the output (not a recompute)."""
    client.post("/api/workflow/open", json={"workflow_key": key})
    _edit(client, key,
          {"op": "step.add", "step": _step("a", "nums", "=ws_nums[mod.source()]()")},
          {"op": "step.add", "step": _step("b", "dbl", '=ws_double[mod.map()](wf["nums"])')})
    r = client.post("/api/run", json={"step_id": "b", "workflow_key": key})
    assert r.status_code == 200, r.json()
    assert r.json()["metrics"]["steps"]["dbl"]["status"] == "completed"
    snap = _edit(client, key, {"op": "step.set", "id": "b", "label": "doubled"})
    assert snap["steps"]["doubled"]["status"] == "completed"


# ── TEST-WF-05 · REQ-WF-005 ──────────────────────────────────────────────────

def test_group_membership_is_cores(client, key):
    """REQ-WF-005: a step inserted inside a group joins it, as core keeps it."""
    client.post("/api/workflow/open", json={"workflow_key": key})
    _edit(client, key,
          {"op": "step.add", "step": _step("a", "nums", "=ws_nums[mod.source()]()")},
          {"op": "step.add", "step": _step("b", "d1", '=ws_double[mod.map()](wf["nums"])')},
          {"op": "step.add", "step": _step("c", "d2", '=ws_double[mod.map()](wf["nums"])')},
          {"op": "group.set", "name": "g", "steps": ["b", "c"]})
    snap = _edit(client, key, {"op": "step.add", "index": 2,
                               "step": _step("x", "d3", '=ws_double[mod.map()](wf["nums"])')})
    assert snap["workflow"]["groups"][0]["steps"] == ["b", "x", "c"]
    assert snap["groups"][0]["steps"] == ["d1", "d3", "d2"]


# ── TEST-WF-06 · REQ-WF-006 ──────────────────────────────────────────────────

def test_save_writes_the_servers_workflow(client, key, tmp_path, monkeypatch):
    """REQ-WF-006: the file holds the server's steps, groups and meta."""
    from SIMPLE_STEPS import main
    saved = {}
    monkeypatch.setattr(main, "save_pipeline",
                        lambda project, pf, overwrite=True: saved.setdefault("pf", pf))
    client.post("/api/workflow/open", json={"workflow_key": key})
    _edit(client, key,
          {"op": "step.add", "step": _step("a", "nums", "=ws_nums[mod.source()]()")},
          {"op": "step.set", "id": "a", "meta": {"notes": "the numbers"}},
          {"op": "workflow.set", "meta": {"notes": "wf notes"}})
    r = client.post("/api/workflow/save", json={"workflow_key": key, "project_id": "p",
                                                "name": "My Flow"})
    assert r.status_code == 200, r.json()
    pf = saved["pf"]
    assert pf.name == "My Flow" and pf.id == "my-flow"
    assert pf.steps[0].formula == "=ws_nums[mod.source()]()"
    assert pf.steps[0].meta["notes"] == "the numbers" and pf.meta["notes"] == "wf notes"
