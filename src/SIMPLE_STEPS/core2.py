"""
core2.py — the app's one seam to core 2.0 (dev_plan/142, ahead of A4; owner,
2026-12-15: integrate now, behind a flag).

The **only** module of the app that imports the new core
(``simple_steps_core.engine``). A route asks it; it asks core; it answers in
the JSON the frontend already reads (``kernels.snapshot``, ``kernels.view``).
It decides nothing itself: whether an expression is valid, a step's status,
a cell's state are all core's.

**Which workflows come here:** a workflow saved in core 2.0's format
(``format_version: 2``, steps as ``{name, expression}`` in 2.0's syntax). A
workflow in the app's own format stays on 1.x (``kernels.py``), unchanged.
Nothing is translated between the two (owner, 2026-12-15).

**What changes as core does:** when core ships ``k.handle`` (2.0.0a1), the
inside of each function here becomes a message; the routes don't change.
What core hasn't built yet is asked with ``simple_steps_core.planned``.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from typing import Any

#: the saved format a 2.0 workflow is written in
FORMAT = 2


def is_v2(doc: dict[str, Any] | None) -> bool:
    """Whether *doc* is a workflow in core 2.0's format, so it opens here."""
    return bool(doc) and doc.get("format_version") == FORMAT and all(
        "expression" in s for s in doc.get("steps", []))


@dataclass
class _Live:
    kernel: Any
    doc: dict[str, Any]
    lock: threading.Lock


_LIVE: dict[tuple, _Live] = {}
_GUARD = threading.Lock()


def _tools() -> list:
    from .catalog import _tools as app_tools
    return list(app_tools())


def _plain(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _live(session_id: str, key: str) -> _Live | None:
    with _GUARD:
        return _LIVE.get((session_id, key))


# ── open, read ──────────────────────────────────────────────────────────────

def open_workflow(session_id: str, key: str, doc: dict[str, Any],
                  tools: list | tuple | None = None, types: list | tuple = (),
                  loaded: dict | None = None) -> dict[str, Any]:
    """Open *doc* (core 2.0's format) as workflow *key*: a new kernel, its
    resources defined, each step assigned in order, nothing run. A step core
    refuses is kept out and said under ``refused``, with core's reason,
    rather than failing the open. *tools*: the tools it may call; by default
    the app's declared ones (an example from ``simple_steps_core.examples``
    brings its own). *types*, *loaded*: its resource types and the
    ready-made resources it's given (the app's own aren't wired yet)."""
    from simple_steps_core.engine import Kernel
    from simple_steps_core.lang import TextError
    if not is_v2(doc):
        raise ValueError("not a core 2.0 workflow (format_version 2, steps as name and "
                         "expression): open it with kernels.open_workflow")
    k = Kernel(tools=_tools() if tools is None else list(tools), resources=list(types), loaded=loaded)
    refused: dict[str, str] = {}
    for r, spec in (doc.get("resources") or {}).items():
        try:
            if spec["source"] == "defined":           # the workflow's own: type and settings
                k.workflow.define(r, spec["type"], **spec.get("settings", {}))
            else:                                     # ready-made: only its saved overrides
                k.workflow.define(r, **spec.get("overrides", {}))
        except (TypeError, ValueError) as e:
            refused[f'res["{r}"]'] = str(e)
    for s in doc["steps"]:
        try:
            k.workflow[s["name"]] = s["expression"]
        except TextError as e:                       # today: refused, not kept (D52 will keep it, invalid)
            refused[s["name"]] = str(e)
    live = _Live(k, dict(doc), threading.Lock())
    with _GUARD:
        _LIVE[(session_id, key)] = live
    out = snapshot(session_id, key)
    if refused:
        out["refused"] = refused
    return out


def _step_summary(w: Any, name: str) -> dict[str, Any]:
    step = w[name]
    st = step.status
    problems = [str(p) for p in st.problems]
    text = step.expression.text
    runs = step.data.ledger.runs
    current = runs.loc[runs["current"] == True, "run"].tolist() if len(runs) else []
    return {
        "status": str(st),
        "stale_reason": st.why if st == "stale" else None,
        "why": st.why,
        "problems": problems,
        "warnings": [str(x) for x in st.warnings],
        "formula": text,
        "view_key": hashlib.sha1(json.dumps(
            [str(st), st.why, text, problems, current], default=str).encode()).hexdigest()[:12],
    }


def snapshot(session_id: str, key: str) -> dict[str, Any] | None:
    """Workflow *key* as ``kernels.snapshot`` answers it: its version, its
    document, each step's status. None if it isn't open here."""
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        w = live.kernel.workflow
        return {"engine": "2.0", "version": w.version, "workflow": live.doc,
                "steps": {n: _step_summary(w, n) for n in w.steps}, "groups": []}


def view(session_id: str, key: str, name: str, start: int = 0,
         stop: int = 50) -> dict[str, Any] | None:
    """A page of step *name*, as ``kernels.view`` answers it: each cell with
    its value, state and why; the step's status and columns. Read off core's
    ``data.sheet`` and ``data.ledger`` (no cell is computed here)."""
    from .cell_types import cell
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        w = live.kernel.workflow
        if name not in w.steps:
            return None
        step = w[name]
        st, data = step.status, step.data
        sheet = data.sheet
        types = {r["column"]: r["type"] for _, r in data.ledger.columns.iterrows()}
        odd = {(int(r["row"]), str(r["column"])): (r["state"], r["why"])
               for _, r in data.ledger.cells.iterrows()}
        columns = [str(c) for c in sheet.columns]
        cells: list[dict[str, Any]] = []
        for position in range(start, min(stop, len(sheet))):
            for column in columns:
                state, why = odd.get((position, column), ("known", None))
                value = sheet.iloc[position][column] if state == "known" else None
                out = cell(position, column, value, preview=False)
                out.update(state=state, type=types.get(column), id=position)
                if why:
                    out["error"] = str(why)
                cells.append(out)
        return {
            "step": name, "state": str(st),
            "summary": str(st) + (f": {st.why}" if st.why else ""),
            "bindings": {}, "problems": [str(p) for p in st.problems], "plan": None,
            "columns": [{"name": c, "type": types.get(c)} for c in columns],
            "row_count": len(sheet), "window": _plain([start, min(stop, len(sheet))]),
            "cells": cells, "running": False,
        }


# ── run ─────────────────────────────────────────────────────────────────────

def run(session_id: str, key: str, name: str | None = None) -> dict[str, Any] | None:
    """Run step *name* (what it reads first), or the whole workflow; then the
    snapshot. Carries on past a failed step, as core does (D50)."""
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        w = live.kernel.workflow
        if name is None:
            w.run()
        else:
            w[name].run()
    return snapshot(session_id, key)


def close(session_id: str, key: str) -> None:
    """Forget workflow *key*'s kernel here."""
    with _GUARD:
        _LIVE.pop((session_id, key), None)
