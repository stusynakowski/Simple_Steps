"""core2_check.py — does the adapter (src/SIMPLE_STEPS/core2.py) give what
core gives? (dev_plan/142 §6.1, "equal", ahead of A4.)

For each of the app's examples that core has in its own 2.0 syntax (core's
``tests/acceptance/``, in the submodule), open the workflow through the
adapter, run it, and compare every step's status and every cell with the
same workflow run in core directly. Prints ✓ / ✗ per workflow; exits 1 on any ✗.

    .venv/bin/python scripts/core2_check.py
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CORE = REPO / "external" / "simple-steps-core" / "tests" / "acceptance"
EXAMPLES = REPO / "src" / "SIMPLE_STEPS" / "examples"

#: (the example's tools module, core's 2.0 copy of its workflow)
CASES = [
    ("basic", "basic_tools", CORE / "basic" / "table-tools.simple-steps-workflow"),
    ("basic", "basic_tools", CORE / "basic" / "all-orchestrations.simple-steps-workflow"),
]


def same(value):
    """A value as the frontend receives it: JSON (a tuple is a list), a
    missing value (None, NaN) as null."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return json.loads(json.dumps(value, default=str))


def direct(doc: dict) -> dict:
    """The workflow run in core alone: each step's status, and its sheet's values."""
    from simple_steps_core.engine import Kernel

    from SIMPLE_STEPS import core2
    k = Kernel(tools=core2._tools())
    for s in doc["steps"]:
        k.workflow[s["name"]] = s["expression"]
    k.workflow.run()
    return {n: (str(k.workflow[n].status),
                [[same(v) for v in row] for row in k.workflow[n].data.sheet.values.tolist()])
            for n in k.workflow.steps}


def through_adapter(doc: dict) -> dict:
    """The same, opened and run through the adapter, read back as the UI would."""
    from SIMPLE_STEPS import core2
    opened = core2.open_workflow("check", doc["id"], doc)
    assert not opened.get("refused"), opened.get("refused")
    snap = core2.run("check", doc["id"])
    out = {}
    for n, s in snap["steps"].items():
        v = core2.view("check", doc["id"], n, 0, 10**6)
        rows: dict = {}
        for c in v["cells"]:
            rows.setdefault(c["row_id"], {})[c["column_id"]] = c
        grid = [[("known", same(rows[r][col["name"]]["value"]))
                 if rows[r][col["name"]]["state"] == "known" else None
                 for col in v["columns"]] for r in sorted(rows)]
        out[n] = (s["status"], grid)
    core2.close("check", doc["id"])
    return out


def main() -> int:
    bad = 0
    for folder, module, path in CASES:
        sys.path.insert(0, str(EXAMPLES / folder))
        importlib.import_module(module)                  # declares its tools
        doc = json.loads(path.read_text())
        want, got = direct(doc), through_adapter(doc)
        wrong = []
        for n, (status, sheet) in want.items():
            g_status, g_grid = got.get(n, (None, None))
            known = [[v for v, g in zip(row, grow) if g is not None]
                     for row, grow in zip(sheet, g_grid or [])]
            g_known = [[g[1] for g in grow if g is not None] for grow in (g_grid or [])]
            if status != g_status or len(sheet) != len(g_grid or []) or known != g_known:
                wrong.append(f"{n}: core {status}, adapter {g_status}")
        mark = "✓" if not wrong else "✗"
        print(f"{mark} {path.name}: {len(want)} steps, "
              f"{sum(s == 'completed' for s, _ in want.values())} completed"
              + "".join(f"\n    {w}" for w in wrong))
        bad += bool(wrong)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
