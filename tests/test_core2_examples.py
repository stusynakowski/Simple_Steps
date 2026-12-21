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
#: fails if one goes (take it off) or another appears
KNOWN = {
    # pd.NA (a nullable int column's missing value) isn't plain to cell_types.is_plain
    # (pd.NaT is), so the grid types it "text" and shows "<NA>", not an empty cell
    "all-orchestrations": ["failure: row 1 [{'withheld': 'text'}], should be [None]",
                           "failure: row 3 [{'withheld': 'text'}], should be [None]"],
}


@pytest.mark.parametrize("name", examples.names())
def test_the_adapter_gives_what_core_gives(name):
    if examples.missing(name):
        pytest.skip(f"{name} needs {', '.join(examples.missing(name))}")
    session = "test-core2-examples"
    opened = core2.open_workflow(session, name, examples.saved(name), tools=examples.get(name).tools)
    try:
        assert not opened.get("refused"), opened.get("refused")
        assert opened["engine"] == "2.0"
        assert set(opened["steps"]) == set(examples.get(name).expected)
        core2.run(session, name)
        assert examples.compare(name, read_back(session, name)) == KNOWN.get(name, [])
    finally:
        core2.close(session, name)


def test_a_workflow_in_the_app_s_format_is_not_opened_here():
    with pytest.raises(ValueError, match="not a core 2.0 workflow"):
        core2.open_workflow("test-core2-examples", "x", {"steps": [{"name": "a", "formula": "=f()"}]})
