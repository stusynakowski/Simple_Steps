"""
The adapter gives what core gives (dev_plan/142; owner, 2026-12-17: "migrate
all of the example workflows and tests over to this side as core python. then
we can import them and test them in the main application as well").

Core's examples (``simple_steps_core.examples``) each carry what every step
should give, and core checks that in its own tests. Here each is opened the way
the app opens a 2.0 workflow (its saved form, through ``core2``), run, and read
back from the JSON the frontend gets (``core2.snapshot``, ``core2.view``). A
difference is the adapter's: core already agreed with the record.
"""
from __future__ import annotations

import pytest

examples = pytest.importorskip("simple_steps_core.examples")

from SIMPLE_STEPS import core2


def shown(cell: dict):
    """One cell as the frontend gets it: a known cell its value; a typed one
    whose value the grid doesn't carry (an image, a figure: it gets a summary)
    withheld, with its type; any other its state and why."""
    if cell["state"] != "known":
        return {"state": cell["state"], "why": cell.get("error")}
    if cell.get("cell_type") and cell["value"] is None:
        return {examples.WITHHELD: cell["cell_type"]}
    return cell["value"]


def read_back(session: str, key: str) -> dict:
    """Each step as the frontend reads it: its status, its columns, and each
    row's cells as ``shown``."""
    out = {}
    for name, step in core2.snapshot(session, key)["steps"].items():
        view = core2.view(session, key, name, 0, 10**6)
        columns = [c["name"] for c in view["columns"]]
        rows: dict = {}
        for c in view["cells"]:
            rows.setdefault(c["row_id"], {})[c["column_id"]] = c
        out[name] = {
            "status": step["status"], "columns": columns,
            "rows": [[shown(rows[r][col]) for col in columns] for r in sorted(rows)],
        }
    return out


#: differences the adapter is known to have, each exactly, with why: the test
#: fails if one goes (take it off) or another appears. (pd.NA shown as "<NA>"
#: was the first, fixed in cell_types.is_plain, 2026-12-21.)
KNOWN: dict = {}


@pytest.mark.parametrize("name", examples.names())
def test_the_adapter_gives_what_core_gives(name):
    if examples.missing(name):
        pytest.skip(f"{name} needs {', '.join(examples.missing(name))}")
    session = "test-core2-examples"
    example = examples.get(name)
    opened = core2.open_workflow(session, name, examples.saved(name), tools=example.tools,
                                 types=example.types,
                                 loaded=example.loaded() if example.loaded else None)
    try:
        assert not opened.get("refused"), opened.get("refused")
        assert opened["engine"] == "2.0"
        assert set(opened["steps"]) == set(example.expected)
        core2.run(session, name)
        assert examples.compare(name, read_back(session, name)) == KNOWN.get(name, [])
    finally:
        core2.close(session, name)


def test_a_workflow_in_the_app_s_format_is_not_opened_here():
    with pytest.raises(ValueError, match="not a core 2.0 workflow"):
        core2.open_workflow("test-core2-examples", "x", {"steps": [{"name": "a", "formula": "=f()"}]})


def test_the_app_s_own_workflow_files_never_open_in_core_2():
    """Only a file that says it's written in core 2.0's syntax opens there
    (core's D71, "core": "2.0"): the app's own files are format_version 2
    with {name, expression} steps too, in 1.x's syntax (found 2026-12-21)."""
    import json
    from pathlib import Path
    files = sorted((Path(__file__).resolve().parents[1] / "src" / "SIMPLE_STEPS" / "examples")
                   .rglob("*.simple-steps-workflow"))
    assert len(files) >= 13
    for f in files:
        assert not core2.is_v2(json.loads(f.read_text())), f.name
    for name in examples.names():
        assert core2.is_v2(examples.saved(name)), name


@pytest.mark.parametrize("name", examples.scenarios() if hasattr(examples, "scenarios") else [])
def test_each_scenario_through_the_adapter_stage_by_stage(name):
    """Core's scenarios (a workflow changed over time: lazy runs, D58), replayed
    through the adapter with core's messages, each stage read back as the
    frontend reads it: what each step gives agrees with core's record. (The
    calls each stage made are core's to check: the grid doesn't count them.)"""
    sc = examples.scenario(name)
    session = "test-core2-scenarios"
    core2.open_workflow(session, name, {"format_version": 2, "core": "2.0", "steps": []},
                        tools=sc.tools, types=sc.types, loaded=sc.loaded() if sc.loaded else None)
    try:
        got = {}
        for label, messages in sc.stages:
            for m in messages:
                reply = core2.send(session, name, examples.addressed(
                    m, core2.send(session, name, {"type": "Snapshot"})))
                assert reply["type"] != "Refused", (label, m, reply)
            got[label] = read_back(session, name)
        assert examples.compare_scenario(name, got) == []
    finally:
        core2.close(session, name)
