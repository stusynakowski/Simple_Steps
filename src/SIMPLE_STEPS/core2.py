"""
core2.py — the app's one seam to core 2.0 (dev_plan/142, ahead of A4; owner,
2026-12-15: integrate now, behind a flag).

The **only** module of the app that imports the new core
(``simple_steps_core.engine``). A route asks it; it asks core; it answers in
the JSON the frontend already reads (``kernels.snapshot``, ``kernels.view``).
It decides nothing itself: whether an expression is valid, a step's status,
a cell's state are all core's.

**Which workflows come here:** a workflow file that says it's written in
core 2.0's syntax, ``"core": "2.0"`` (core's D71). Every other file, the
app's own (``format_version: 2`` too, in 1.x's syntax), stays on 1.x
(``kernels.py``), unchanged.
Nothing is translated between the two (owner, 2026-12-15).

**How it asks core:** only with core's messages, ``k.handle`` (core's
``simple_steps_core.messages``, contract ``2.0.0a1``; D69, D70): steps by
core's id, each change on the workflow's version. What core hasn't built yet
is asked with ``simple_steps_core.planned``.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass
from typing import Any

#: the saved format a 2.0 workflow is written in
FORMAT = 2


#: what a workflow file written in core 2.0's syntax carries (core's D71)
CORE = "2.0"


def is_v2(doc: dict[str, Any] | None) -> bool:
    """Whether *doc* is a workflow written in core 2.0's syntax, so it opens
    here: it says so, ``"core": "2.0"`` (D71). The app's own files are
    ``format_version`` 2 with ``{name, expression}`` steps too, in 1.x's
    syntax: the shape alone can't tell them apart."""
    return bool(doc) and doc.get("core") == CORE and doc.get("format_version") == FORMAT and all(
        "expression" in s for s in doc.get("steps", []))


@dataclass
class _Live:
    kernel: Any
    doc: dict[str, Any]
    lock: threading.Lock
    #: the folder core keeps it in as it goes (D74), None in memory only
    folder: str | None = None
    #: what it was opened with (tools, resources, loaded), to open it again
    given: dict[str, Any] | None = None
    #: opened from its folder as it was, so the document's steps are a change to it
    reopened: bool = False


_LIVE: dict[tuple, _Live] = {}
_GUARD = threading.Lock()


def _tools() -> list:
    """The tools a 2.0 workflow may call: the App's (core 2.0's own may be
    among them, ``App(tools=[…])``), then every declared one, a name once."""
    from . import application
    from .catalog import _tools as app_tools
    app = application.CURRENT
    out: dict[str, Any] = {}
    for t in [*(app.tools if app else []), *app_tools()]:
        out.setdefault(getattr(t, "name", None) or getattr(t, "id", None) or t.__name__, t)
    return list(out.values())


def _types() -> list:
    """The resource types a 2.0 workflow may define: the App's."""
    from . import application
    return list(application.CURRENT.resource_types) if application.CURRENT else []


def _loaded() -> dict | None:
    """The ready-made resources a 2.0 workflow is given: the App's core 2.0 ones."""
    from simple_steps_core.lang import Loaded
    from . import application
    app = application.CURRENT
    got = {n: l for n, l in (app.loaded if app else {}).items() if isinstance(l, Loaded)}
    return got or None


def _live(session_id: str, key: str) -> _Live | None:
    with _GUARD:
        return _LIVE.get((session_id, key))


# ── messages ────────────────────────────────────────────────────────────────

def _ask(live: _Live, message: dict[str, Any]) -> dict[str, Any]:
    """*message* (JSON) to core's ``k.handle``; its reply (JSON). Everything
    this module asks core goes through here: the app speaks core's messages
    (simple_steps_core.messages), never its objects."""
    return live.kernel.handle(message)


def _version(live: _Live) -> int:
    return _ask(live, {"type": "Snapshot"})["version"]


def _change(live: _Live, message: dict[str, Any]) -> dict[str, Any]:
    """A change, made on the workflow's version now (UI3)."""
    return _ask(live, {**message, "version": _version(live)})


def _said(reply: dict[str, Any]) -> str:
    return "; ".join(p["message"] for p in reply.get("problems", []))


# ── open, read ──────────────────────────────────────────────────────────────

def _holds_workflow(folder: str | None) -> bool:
    import os
    return bool(folder) and os.path.exists(os.path.join(folder, "workflow.json"))


def _kernel(folder: str | None, given: dict[str, Any]) -> tuple[Any, bool]:
    """A kernel kept in *folder* as it goes (D74), and whether it was opened
    from there as it was, nothing re-run (``Kernel.open``, D76's reload).
    A folder core can't open (a tool gone, a file it can't read) is set
    aside, saying why, and a fresh kernel starts there, as 1.x's
    ``kernels._restore`` does."""
    import os
    import shutil
    from simple_steps_core.engine import Kernel
    if not folder:
        return Kernel(**given), False
    if _holds_workflow(folder):
        try:
            return Kernel.open(folder, **given), True
        except Exception as exc:
            aside = folder + ".unreadable"
            print(f"  2.0 workflow at {folder!r} not reopened, starting fresh "
                  f"(the old one is at {aside!r}): {exc}")
            shutil.rmtree(aside, ignore_errors=True)
            os.replace(folder, aside)
    return Kernel(**given, folder=folder), False


def open_workflow(session_id: str, key: str, doc: dict[str, Any],
                  tools: list | tuple | None = None, types: list | tuple | None = None,
                  loaded: dict | None = None, folder: str | None = None) -> dict[str, Any]:
    """Open *doc* (core 2.0's format) as workflow *key*: a new kernel, its
    resources defined, each step added in order, nothing run, all as core's
    messages. A step core can't accept is kept, invalid, saying why (D52);
    what core refuses outright (a resource it can't define, text that isn't
    Python) is said under ``refused``, rather than failing the open.
    *tools*: the tools it may call; by default the app's declared ones (an
    example from ``simple_steps_core.examples`` brings its own). *types*,
    *loaded*: its resource types and the ready-made resources it's given; by
    default the App's. *folder*: where core keeps it as it goes (D74; 016
    piece 1); one that holds it already is opened as it was, nothing re-run,
    and *doc* is then left to ``sync`` to apply as a change."""
    if not is_v2(doc):
        raise ValueError("not a core 2.0 workflow (format_version 2, steps as name and "
                         "expression): open it with kernels.open_workflow")
    given = dict(tools=_tools() if tools is None else list(tools),
                 resources=_types() if types is None else list(types),
                 loaded=_loaded() if loaded is None else loaded)
    k, reopened = _kernel(folder, given)
    live = _Live(k, dict(doc), threading.Lock(), folder, given, reopened)
    refused: dict[str, str] = {}
    with live.lock:
        if reopened:
            doc = {"steps": []}                       # its own already; sync applies the difference
        for r, spec in (doc.get("resources") or {}).items():
            defined = spec["source"] == "defined"       # the workflow's own, or ready-made: its overrides
            reply = _change(live, {"type": "DefineResource", "name": r,
                                   "resource_type": spec["type"] if defined else None,
                                   "settings": spec.get("settings" if defined else "overrides", {})})
            if reply["type"] == "Refused":
                refused[f'res["{r}"]'] = _said(reply)
        for s in doc["steps"]:
            reply = _change(live, {"type": "AddStep", "name": s["name"], "text": s["expression"]})
            if reply["type"] == "Refused":
                refused[s["name"]] = _said(reply)
    with _GUARD:
        _LIVE[(session_id, key)] = live
    out = snapshot(session_id, key)
    if refused:
        out["refused"] = refused
    return out


def _summary(step: dict[str, Any]) -> dict[str, Any]:
    st = step["status"]
    problems = [p["message"] for p in st["problems"]]
    return {
        "id": step["id"],
        "status": st["word"],
        "stale_reason": st["why"] if st["word"] == "stale" else None,
        "why": st["why"],
        "problems": problems,
        "warnings": list(st["warnings"]),
        "formula": step["text"],
        "written": step["written"],
        "view_key": hashlib.sha1(json.dumps(
            [st["word"], st["why"], step["written"], step["text"], problems], default=str
        ).encode()).hexdigest()[:12],
    }


def snapshot(session_id: str, key: str) -> dict[str, Any] | None:
    """Workflow *key* as ``kernels.snapshot`` answers it: its version, its
    document, each step's status (by name, its core id beside). None if it
    isn't open here."""
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        snap = _ask(live, {"type": "Snapshot"})
    return {"engine": "2.0", "contract": snap["contract"], "version": snap["version"],
            "workflow": live.doc, "steps": {s["name"]: _summary(s) for s in snap["steps"]},
            "groups": _sections(snap)}


# ── sections (the UI's groups; 016 piece 2, core's A1) ──────────────────────

def _sections(snap: dict[str, Any], refused: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Each section as core has it (``SnapshotOf.sections``), in the shape
    ``kernels.group_summary`` gives the UI: its steps by name, its status,
    which of its steps need a run; then each core refused, with why."""
    names = {s["id"]: s["name"] for s in snap["steps"]}
    out = [{"name": x["name"], "steps": [names.get(i, i) for i in x["steps"]], "state": x["status"],
            "needs_run": [names.get(i, i) for i in x["needs_run"]]} for x in snap["sections"]]
    return out + [{"name": n, "steps": [], "state": "invalid", "problem": p}
                  for n, p in (refused or {}).items()]


def sync_sections(session_id: str, key: str,
                  groups: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Make core's sections match the app's *groups* (``[{name, steps}]``,
    steps by name, ``workflow_doc.groups_decl``), with core's messages:
    ``RemoveSection`` for one that changed or went, ``SetSection {first,
    last}`` for one new or changed, as ``kernels.sync_groups`` does for 1.x.
    A renamed group is one removed and one set: nothing a section holds
    (its status, which needs a run) is its own. Answers the sections as core
    keeps them (``_sections``), so what's saved is core's membership."""
    live = _live(session_id, key)
    if live is None:
        return []
    refused: dict[str, str] = {}
    with live.lock:
        snap = _ask(live, {"type": "Snapshot"})
        if groups is not None:
            ids = {s["name"]: s["id"] for s in snap["steps"]}
            want = {}
            for g in groups:
                members = [ids[str(n)] for n in g.get("steps") or [] if str(n) in ids]
                if g.get("name") and members:
                    want[str(g["name"])] = members
            kept = {x["name"] for x in snap["sections"] if want.get(x["name"]) == list(x["steps"])}
            for x in snap["sections"]:
                if x["name"] not in kept:
                    _change(live, {"type": "RemoveSection", "name": x["name"]})
            for name, members in want.items():
                if name not in kept:
                    reply = _change(live, {"type": "SetSection", "name": name,
                                           "first": members[0], "last": members[-1]})
                    if reply["type"] == "Refused":
                        refused[name] = _said(reply)
            snap = _ask(live, {"type": "Snapshot"})
    return _sections(snap, refused)


def _id(live: _Live, name: str) -> str | None:
    snap = _ask(live, {"type": "Snapshot"})
    return next((s["id"] for s in snap["steps"] if s["name"] == name), None)


def _stand_in(described: dict[str, Any]) -> Any:
    """What core's description of a rich value (``{"kind": …}``) stands for,
    enough for the app's cell types to name and summarize it as the grid
    shows any typed cell (its icon and summary, owner 2026-10-30): an array
    as one of its shape and dtype taking no memory (core sends no pixels; an
    image is loaded only when explored), a table or figure from the data core
    sends. None when it isn't one."""
    import numpy as np
    import pandas as pd
    kind = described.get("kind")
    if kind == "array":
        zero = np.zeros(1, dtype=described["dtype"])
        return np.lib.stride_tricks.as_strided(zero, shape=tuple(described["shape"]),
                                               strides=(0,) * len(described["shape"]))
    if kind == "table":
        return pd.DataFrame(described["rows"], columns=described["columns"])
    if kind == "figure":
        try:
            import plotly.graph_objects as go
            return go.Figure({k: v for k, v in described.items() if k != "kind"})
        except Exception:
            return None
    return None


def view(session_id: str, key: str, name: str, start: int = 0,
         stop: int = 50) -> dict[str, Any] | None:
    """A page of step *name*, as ``kernels.view`` answers it: each cell with
    its value, state and why; the step's status and columns. From core's
    ``GetSheet`` and ``GetStatus`` (no cell is computed here)."""
    from .cell_types import cell
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        identity = _id(live, name)
        if identity is None:
            return None
        st = _ask(live, {"type": "GetStatus", "step": identity})
        page = _ask(live, {"type": "GetSheet", "step": identity, "start": start, "stop": stop})
    types = dict(zip(page["columns"], page["types"]))
    cells: list[dict[str, Any]] = []
    for offset, row in enumerate(page["rows"]):
        position = page["start"] + offset
        for column, got in zip(page["columns"], row):
            odd = isinstance(got, dict) and set(got) == {"state", "why"}
            rich = None if odd or not isinstance(got, dict) or "kind" not in got else _stand_in(got)
            if rich is not None:          # a typed cell: its summary, no value (loaded when explored)
                out = {**cell(position, column, rich, preview=False), "value": None}
            else:
                out = cell(position, column, None if odd else got, preview=False)
            out.update(state=got["state"] if odd else "known", type=types.get(column), id=position)
            if odd and got["why"]:
                out["error"] = got["why"]
            cells.append(out)
    problems = [p["message"] for p in st["problems"]]
    return {
        "step": name, "state": st["word"],
        "summary": st["word"] + (f": {st['why']}" if st["why"] else ""),
        "bindings": {}, "problems": problems, "plan": None,
        "columns": [{"name": c, "type": types.get(c)} for c in page["columns"]],
        "row_count": page["row_count"], "window": [page["start"], page["stop"]],
        "cells": cells, "running": False,
    }


# ── run ─────────────────────────────────────────────────────────────────────

def run(session_id: str, key: str, name: str | None = None) -> dict[str, Any] | None:
    """Run step *name* (what it reads first), or the whole workflow, with
    core's ``Run`` (synchronous in a1, D70); then the snapshot. Carries on
    past a failed step, as core does (D50)."""
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        target = None if name is None else _id(live, name)
        if name is not None and target is None:
            return None
        _ask(live, {"type": "Run", "target": target})
    return snapshot(session_id, key)


# ── the UI's calls: sync and run (the frontend unchanged but for "core") ────

def _text(formula: str | None) -> str:
    """A step's expression from the frontend's formula (``=…``)."""
    text = (formula or "").strip()
    return text[1:].lstrip() if text.startswith("=") else text


def _doc_of(key: str, steps: list[dict[str, Any]], resources: dict | None) -> dict[str, Any]:
    return {"format_version": FORMAT, "core": CORE, "id": key, "name": key,
            "resources": dict(resources or {}),
            "steps": [{"name": str(s["name"]), "expression": _text(s.get("formula"))} for s in steps]}


def _whole(live: _Live, identity: str) -> dict[str, Any]:
    """Step *identity*'s whole sheet in one ``GetSheet`` (a stop past its end)."""
    return _ask(live, {"type": "GetSheet", "step": identity, "start": 0, "stop": 2**62})


def _frame(live: _Live, identity: str) -> Any:
    """Step *identity*'s whole sheet, as a table for the app's result store,
    read with ``GetSheet`` (a cell that isn't known is empty; a rich value
    arrives described by its kind, until M11)."""
    return _frame_of(_whole(live, identity))


def _frame_of(page: dict[str, Any]) -> Any:
    """A ``Sheet`` as a table for the app's result store."""
    import pandas as pd
    rows = [[None if isinstance(v, dict) and set(v) == {"state", "why"} else v for v in row]
            for row in page["rows"]]
    return pd.DataFrame(rows, columns=page["columns"])


def _store_outputs(live: _Live, names: list[str], store: Any,
                   snap: dict[str, Any] | None = None) -> dict[str, str]:
    """Each of *names* that has data stored as a ref; *snap*, the workflow as
    just read, saves reading it again."""
    if store is None or not names:
        return {}
    snap = snap or _ask(live, {"type": "Snapshot"})
    by_name = {s["name"]: s for s in snap["steps"]}
    out: dict[str, str] = {}
    for name in names:
        step = by_name.get(name)
        if store is not None and step is not None and step["status"]["word"] in ("completed", "stale", "failed"):
            out[name] = store(_frame(live, step["id"]))
    return out


def sync(session_id: str, key: str, steps: list[dict[str, Any]], resources: dict | None = None,
         store: Any = None, renames: dict[str, str] | None = None, answer: bool = True,
         **opening: Any) -> dict[str, Any]:
    """The frontend's ``/api/workflow/sync`` for a 2.0 workflow: its steps
    (``{name, formula, ref?}``, in order) made core's, with core's messages,
    nothing run: a renamed step renamed (*renames*, old name → new, so it
    keeps its outputs), a step gone removed, a new one added, a changed one
    set, then the order. Answers as ``kernels.sync_only``: every step's state,
    refs for outputs the UI has none for, and what core refused, by step.
    *opening*: ``open_workflow``'s tools, types, loaded, the first time.
    *answer* False (a run syncing first) skips reading the answer back. The
    workflow is read again only after something changed it."""
    live = _live(session_id, key)
    refused: dict[str, str] = {}
    rewritten: dict[str, tuple[str, str]] = {}          # step → (its text before, core's after)
    differs = live is not None
    if live is None:
        from .kernels import v2_folder
        opening.setdefault("folder", v2_folder(session_id, key))
        open_workflow(session_id, key, _doc_of(key, steps, resources), **opening)
        live = _live(session_id, key)
        differs = live.reopened          # from its folder: the document may have moved on
    if differs:
        with live.lock:
            snap = _ask(live, {"type": "Snapshot"})
            ids = {s["name"]: s["id"] for s in snap["steps"]}
            written = {s["id"]: s["written"] for s in snap["steps"]}
            changed = False
            for old, new in (renames or {}).items():
                if old in ids and old != new:
                    reply = _change(live, {"type": "RenameStep", "step": ids[old], "name": new})
                    changed = True
                    if reply["type"] == "Refused":
                        refused[new] = _said(reply)
            if changed:
                snap = _ask(live, {"type": "Snapshot"})
                # a rename rewrote its readers' text (D46; 016 piece 3): a step
                # the document still has as it was takes core's, not sent back
                for s in snap["steps"]:
                    if s["id"] in written and s["written"] != written[s["id"]]:
                        rewritten[s["name"]] = (written[s["id"]], s["written"])
            want = []
            for s in steps:
                name, text = str(s["name"]), _text(s.get("formula"))
                before, after = rewritten.get(name, (None, None))
                want.append((name, after if text == before else text))
            names = {n for n, _ in want}
            gone = [s for s in reversed(snap["steps"]) if s["name"] not in names]
            for step in gone:                                  # gone: removed, readers invalid (D52)
                reply = _change(live, {"type": "RemoveStep", "step": step["id"], "force": True})
                if reply["type"] == "Refused":
                    refused[step["name"]] = _said(reply)
            if gone:
                snap = _ask(live, {"type": "Snapshot"})
            have = {s["name"]: s for s in snap["steps"]}
            changed = bool(gone)
            for at, (name, text) in enumerate(want):
                if name not in have:
                    reply = _change(live, {"type": "AddStep", "name": name, "text": text,
                                           "at": min(at, len(have))})
                    have[name] = {"written": text}
                elif have[name]["written"] != text:
                    reply = _change(live, {"type": "SetExpression", "step": have[name]["id"], "text": text})
                else:
                    continue
                changed = True
                if reply["type"] == "Refused":
                    refused[name] = _said(reply)
            if changed:
                snap = _ask(live, {"type": "Snapshot"})      # the order the UI shows
            order = [s["name"] for s in snap["steps"]]
            ids = {s["name"]: s["id"] for s in snap["steps"]}
            for at, (name, _) in enumerate(want):
                if name in order and order.index(name) != at:
                    reply = _change(live, {"type": "MoveStep", "step": ids[name], "at": at})
                    if reply["type"] == "Refused":
                        refused[name] = _said(reply)
                    else:
                        order.remove(name)
                        order.insert(at, name)
    if not answer:
        return {}
    with live.lock:
        unseen = [str(s["name"]) for s in steps if not s.get("ref")]
        outputs = _store_outputs(live, unseen, store)
    snap = snapshot(session_id, key)
    return {"steps": snap["steps"], "outputs": outputs, "groups": snap["groups"], "refused": refused,
            "rewritten": {n: after for n, (_, after) in rewritten.items()},
            "engine": "2.0"}


def run_step(session_id: str, key: str, name: str | None, steps: list[dict[str, Any]],
             resources: dict | None = None, store: Any = None, force: bool = False,
             section: str | None = None, **opening: Any) -> tuple[str, dict[str, Any]]:
    """The frontend's ``/api/run`` for a 2.0 workflow: its steps synced, step
    *name* run with ``Run`` (what it reads first; synchronous, D70), or with
    *force* ("run again") ``Refresh``: the tool called again though nothing in
    its recipe changed. Each step that ran stored as a ref. Answers as
    ``kernels`` does: the step's ref and
    its metrics (rows, columns, failed cells and why, the steps' states, the
    other outputs). A step that can't run raises ValueError, saying why.
    With *section*, ``RunSection``: its steps only, each on what its inputs
    show, answered as its last step (as 1.x runs a group, dev_plan/141)."""
    sync(session_id, key, steps, resources, store=None, answer=False, **opening)
    live = _live(session_id, key)
    with live.lock:
        first = _ask(live, {"type": "Snapshot"})
        before = {s["name"]: s["status"] for s in first["steps"]}
        if section is not None:              # its steps only; the answer is its last step's
            found = next((x for x in first["sections"] if x["name"] == section), None)
            if found is None:
                raise ValueError(f"no section {section!r} in workflow {key!r}")
            identity = found["steps"][-1]
            name = next(s["name"] for s in first["steps"] if s["id"] == identity)
            done = _ask(live, {"type": "RunSection", "name": section})
        else:
            identity = next((s["id"] for s in first["steps"] if s["name"] == name), None)
            if identity is None:
                raise ValueError(f"no step {name!r} in workflow {key!r}")
            done = (_change(live, {"type": "Refresh", "step": identity}) if force
                    else _ask(live, {"type": "Run", "target": identity}))
        if done["type"] == "Refused":
            raise ValueError(_said(done) or f"{section or name!r} can't run")
        last = _ask(live, {"type": "Snapshot"})
        after = {s["name"]: s["status"] for s in last["steps"]}
        status = done.get("status") or next(s["status"] for s in last["steps"] if s["id"] == identity)
        if status["word"] == "invalid":
            raise ValueError("; ".join(p["message"] for p in status["problems"]) or f"{name!r} can't run")
        ran = [n for n in after if n == name or after[n] != before.get(n)]
        page = _whole(live, identity)                  # read once: stored, and its metrics
        outputs = _store_outputs(live, [n for n in ran if n != name], store, last)
        if store is not None and _status_word(last, name) in ("completed", "stale", "failed"):
            outputs[name] = store(_frame_of(page))
    errors = [{"unit": page["start"] + r, "error": v["why"]}
              for r, row in enumerate(page["rows"]) for v in row
              if isinstance(v, dict) and set(v) == {"state", "why"} and v["state"] == "failed"]
    metrics: dict[str, Any] = {
        "engine": "2.0", "rows": page["row_count"], "columns": list(page["columns"]),
        "units": page["row_count"], "failed": len(errors), "errors": errors,
        # as 1.x says it: failed cells nothing caught (core: the step is
        # failed); caught ones (mod.try_except) leave it completed, D72
        "uncaught_failed": len(errors) if status["word"] == "failed" else 0,
        "warnings": list(status["warnings"]),
        "steps": {s["name"]: _summary(s) for s in last["steps"]}, "groups": _sections(last),
    }
    others = {n: r for n, r in outputs.items() if n != name}
    if others:
        metrics["also_ran"], metrics["outputs"] = list(others), others
    if name not in outputs:
        raise ValueError(f"{name!r} is {status['word']}: {status['why'] or 'no output'}")
    return outputs[name], metrics


def _status_word(snap: dict[str, Any], name: str) -> str | None:
    """Step *name*'s status word in *snap*."""
    return next((s["status"]["word"] for s in snap["steps"] if s["name"] == name), None)


def send(session_id: str, key: str, message: dict[str, Any]) -> dict[str, Any] | None:
    """One of core's messages (JSON) to workflow *key*'s ``k.handle``, and
    its reply; None if the workflow isn't open here. For what the routes
    don't say yet (a refresh, a clear) and for replaying core's scenarios."""
    live = _live(session_id, key)
    if live is None:
        return None
    with live.lock:
        return _ask(live, message)


def close(session_id: str, key: str, discard: bool = False) -> None:
    """Forget workflow *key*'s kernel here, its folder written out first
    (``k.flush()``), so opening it again carries on; *discard*: its folder
    removed too (a session dropped unsaved)."""
    import shutil
    with _GUARD:
        live = _LIVE.pop((session_id, key), None)
    if live is None or not live.folder:
        return
    with live.lock:
        live.kernel.flush()
    if discard:
        shutil.rmtree(live.folder, ignore_errors=True)


def reload(session_id: str, key: str) -> dict[str, Any] | None:
    """Workflow *key* closed and opened again from its folder (core's D76):
    as it is now, nothing re-run, its undo gone, as a spreadsheet reopens.
    None if it isn't open here; ``ValueError`` if it's kept in memory only."""
    live = _live(session_id, key)
    if live is None:
        return None
    if not live.folder:
        raise ValueError(f"workflow {key!r} is kept in memory only: there is no folder to reload")
    from simple_steps_core.engine import Kernel
    with live.lock:
        live.kernel.flush()
        live.kernel = Kernel.open(live.folder, **live.given)
    return snapshot(session_id, key)


# ── the step editor's parts (dev_plan/144 E1, E2) ───────────────────────────
#
# Core reads the text (``lang.read``, shorthand as written) and prints it
# (``surface_text``); ``Check`` gives its canonical text and status. Python's
# own ``ast`` gives each part's text and place in that printed text, so the
# editor can change one part and send the parts back. No reading rules here.

def _spanner(text: str):
    """The span ``[start, end)`` in characters of an ``ast`` node of *text*
    (``ast`` counts columns in UTF-8 bytes)."""
    lines = text.splitlines(keepends=True) or [""]
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))

    def at(line: int, col: int) -> int:
        return starts[line - 1] + len(lines[line - 1].encode()[:col].decode(errors="ignore"))
    return lambda n: [at(n.lineno, n.col_offset), at(n.end_lineno, n.end_col_offset)]


def _call_parts(text: str) -> dict[str, Any]:
    """*text*'s parts when it's a call, ``tool[modifiers](arguments)``: each
    part's text and span; ``{"kind": "other"}`` for anything else (a table
    verb, a combine), which the editor shows as text."""
    import ast
    tree = ast.parse(text, mode="eval").body
    if not (isinstance(tree, ast.Call) and isinstance(tree.func, ast.Subscript)):
        return {"kind": "other"}
    span = _spanner(text)
    seg = lambda n: text[slice(*span(n))]
    head, inside = tree.func.value, tree.func.slice
    mods = inside.elts if isinstance(inside, ast.Tuple) else [inside]

    def modifier(m: ast.AST) -> dict[str, Any]:
        name = seg(m.func) if isinstance(m, ast.Call) else seg(m)
        word = name[4:] if name.startswith("mod.") else name
        args = ([[None, seg(a)] for a in m.args] + [[k.arg, seg(k.value)] for k in m.keywords]
                if isinstance(m, ast.Call) else [])
        return {"text": seg(m), "span": span(m), "word": word, "shorthand": "." not in word,
                "args": args}
    return {"kind": "call", "tool": {"text": seg(head), "span": span(head)},
            "modifiers": [modifier(m) for m in mods],
            "arguments": [{"name": None, "text": seg(a), "span": span(a), "value_span": span(a)}
                          for a in tree.args]
                         + [{"name": k.arg, "text": seg(k.value), "span": span(k),
                             "value_span": span(k.value)} for k in tree.keywords]}


def _value(v: Any) -> dict[str, Any]:
    """What an argument is bound to, for the editor's chips: a pick of a
    step (its columns, and its rows: ``"each"`` row's own, one row by
    position, or ``"some"``), a resource, or a literal."""
    from simple_steps_core.lang import Literal, Pick, Resource
    if isinstance(v, Pick):
        cols = v.columns if v.columns is None or isinstance(v.columns, str) else list(v.columns)
        rows = "each" if v.rows is None else v.rows if isinstance(v.rows, int) else "some"
        return {"pick": {"step": v.step, "columns": cols, "rows": rows}}
    if isinstance(v, Resource):
        return {"resource": v.name}
    if isinstance(v, (Literal, str, int, float, bool, list, dict, tuple)) or v is None:
        return {"literal": True}
    return {"other": type(v).__name__}


def _joined(parts: dict[str, Any]) -> str:
    """The parts the editor sends back, as one text for core to read."""
    args = ", ".join(a["text"] if not a.get("name") else f'{a["name"]}={a["text"]}'
                     for a in parts.get("arguments", []))
    mods = ", ".join(m["text"] for m in parts.get("modifiers", []))
    return f'{parts["tool"]["text"]}[{mods}]({args})' if mods else f'{parts["tool"]["text"]}({args})'


def expression(session_id: str, key: str | None, text: str | None = None,
               parts: dict[str, Any] | None = None, step: str | None = None) -> dict[str, Any]:
    """A step's expression for the step editor (dev_plan/144 E1, E2): *text*
    as typed, or the editor's *parts* (as this answers them, one changed).

    Answers ``written`` (core's print of what was written, shorthand kept),
    its parts (``tool``, ``modifiers``, ``arguments`` with each one's binding),
    and, when workflow *key* is open here, core's check: ``canonical`` (the
    longhand), its ``classes`` (the modifiers by class), and ``status``.
    *step*: the step it's for, checked where it stands (``CheckProposal``);
    without it, as a step after the last (``Check``). Nothing is recorded.
    ``refused`` when core can't read it, with core's message."""
    from simple_steps_core.lang import TextError, read, surface_text
    text = _joined(parts) if parts is not None else (text or "")
    out: dict[str, Any] = {"written": text, "kind": "other", "refused": None,
                           "canonical": None, "classes": [], "status": None}
    try:
        w = read(text, _tools())
        written = surface_text(w)
    except TextError as e:
        out["refused"] = {"message": str(e), "column": e.column}
        return out
    out.update(_call_parts(written), written=written)
    if out["kind"] == "call" and hasattr(w, "keywords"):       # a tool call as written
        bound = [*w.positional, *(v for _, v in w.keywords)]
        for arg, v in zip(out["arguments"], bound):
            arg.update(_value(v))
    live = _live(session_id, key) if key else None
    if live is None:
        return out
    with live.lock:
        if step:
            reply = _ask(live, {"type": "CheckProposal", "steps": [{"name": step, "text": written}]})
            checked = (reply.get("steps") or [{}])[0]
        else:
            checked = _ask(live, {"type": "Check", "text": written})
    if checked.get("type") == "Refused" or "status" not in checked:
        out["refused"] = {"message": _said(checked) or "core couldn't check it", "column": None}
        return out
    out.update(canonical=checked.get("text"), status=checked.get("status"))
    if out["canonical"]:
        canon = _call_parts(out["canonical"])
        out["classes"] = [{"class": m["word"].split(".")[0], "word": m["word"].split(".", 1)[-1],
                           "args": m["args"]} for m in canon.get("modifiers", [])]
    return out
