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


def read_back(session: str, key: str) -> dict:
    """Each step as the frontend reads it: its status, its columns, and each
    row's cells, a known cell as its value and any other as its state and why."""
    out = {}
    for name, step in core2.snapshot(session, key)["steps"].items():
        view = core2.view(session, key, name, 0, 10**6)
        columns = [c["name"] for c in view["columns"]]
        rows: dict = {}
        for c in view["cells"]:
            rows.setdefault(c["row_id"], {})[c["column_id"]] = c
        out[name] = {
            "status": step["status"], "columns": columns,
            "rows": [[rows[r][col]["value"] if rows[r][col]["state"] == "known"
                      else {"state": rows[r][col]["state"], "why": rows[r][col].get("error")}
                      for col in columns] for r in sorted(rows)],
        }
    return out


@pytest.mark.parametrize("name", examples.names())
def test_the_adapter_gives_what_core_gives(name):
    session = "test-core2-examples"
    opened = core2.open_workflow(session, name, examples.saved(name), tools=examples.get(name).tools)
    try:
        assert not opened.get("refused"), opened.get("refused")
        assert opened["engine"] == "2.0"
        assert set(opened["steps"]) == set(examples.get(name).expected)
        core2.run(session, name)
        assert examples.compare(name, read_back(session, name)) == []
    finally:
        core2.close(session, name)


def test_a_workflow_in_the_app_s_format_is_not_opened_here():
    with pytest.raises(ValueError, match="not a core 2.0 workflow"):
        core2.open_workflow("test-core2-examples", "x", {"steps": [{"name": "a", "formula": "=f()"}]})
