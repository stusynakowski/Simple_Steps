"""
kernels.py — kernels: each open workflow, live (dev_plan/124 phase 2).

Vocabulary (docs/system_design/10-object-model.md): a **session** is a user's
browser connection (the ``ss_session`` cookie); a **kernel** is one workflow,
live, inside a session — core's ``Kernel``, with its catalog; the **kernel
manager** (below) decides which kernels are live and puts the others away.

Each run request carries every step's name and formula; they are
(re)declared in the session's kernel — an unchanged step is left alone, a
changed one makes core mark it and everything after it ``stale`` — and the
step is run there, so row links and staleness carry across steps. Core runs
the inputs that never ran first. The output is still stored under a ref id,
so ``/api/data``, ``/api/cell`` and the grid read it as before; every response
also reports each step's state (core's ``step.state``, ``stale_reason``,
``problems``).

Formulas are in core's syntax (``operation_formula``) or are values; a step
whose formula doesn't parse (the removed older syntax, say) is an empty step
with the parser's reason, so nothing reads what it used to compute.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from simple_steps_core import Kernel as CoreKernel
from simple_steps_core import Operation

from .core_bridge import RunCancelled, interrupt
from .grid_runner import GridStepError, _engine_metrics


@dataclass
class Kernel:
    """One workflow, live: core's kernel, and what hosting it needs."""

    key: str
    k: CoreKernel
    #: The resource declarations it was built with (a change rebuilds it).
    declarations: Dict[str, Any]
    #: step → why its formula couldn't be declared (the parser's reason).
    problems: Dict[str, str] = field(default_factory=dict)
    #: the app's step id → its name, as last synced (to follow renames).
    ids: Dict[str, str] = field(default_factory=dict)
    #: When it was last used (time.monotonic), for the idle culler.
    last_used: float = 0.0
    lock: threading.RLock = field(default_factory=threading.RLock)
    #: The steps a run in progress may run; empty when none is (dev_plan/138 N1).
    running: List[str] = field(default_factory=list)
    #: The thread inside ``k.run``, while it's there (for :func:`cancel`).
    run_thread: Optional[int] = None
    #: The latest sync sent during a run, ``(steps, groups)``: applied when it ends.
    pending: Optional[Tuple[List[Dict[str, Any]], Any]] = None
    #: Guards ``run_thread``, so a cancel never lands outside ``k.run``.
    guard: threading.Lock = field(default_factory=threading.Lock)
    #: The workflow as the server owns it (``workflow_doc``), once opened
    #: (dev_plan/142 A1); None for a kernel only ever synced.
    doc: Optional[Dict[str, Any]] = None
    #: Bumped by every change to ``doc``: what an edit was made on (A2).
    version: int = 0


class RunCancelledError(GridStepError):
    """The run was stopped (:func:`cancel`): its unfinished steps are staged."""


def _hold(s: Kernel) -> bool:
    """Take *s*'s lock for a read, unless a run holds it: then False, and the
    read goes ahead without it. Run against core 1.0.3 (dev_plan/138 N1):
    ``k.view``, ``k.cell``, step states and ``needs_run`` read from another
    thread during ``k.run`` 1,115 times without an error; a running step's
    cells read ``pending``. A sync holds the lock only briefly, so it's waited
    for."""
    while not s.lock.acquire(timeout=0.05):
        if s.running:
            return False
    return True


# ─────────────────────────────────────────────────────────────────────────────
# Kernels: the live workflows, and putting them away
# ─────────────────────────────────────────────────────────────────────────────
#
# As in JupyterHub, a kernel belongs to a session and a workflow; unlike a
# Jupyter kernel it has no hidden state, so it can be saved whole and brought
# back exactly — outputs, versions and row links — without recomputing
# anything: core's session folder (k.save(folder, outputs=True), Kernel.load).
#
# At most MAX_LIVE kernels per session are live (owner, 2026-10-21: one
# workflow is worked on at a time). Opening another saves the least recently
# used one to disk first; one idle for IDLE_SECONDS is saved and freed; all are
# saved when the server stops. Asking for a saved one restores it.

#: Live kernels per session. One, by the owner's rule; raise it to keep
#: several tabs live.
MAX_LIVE = 1
#: A kernel unused this long is saved to disk and freed.
IDLE_SECONDS = 30 * 60
#: Whether kernels are saved to disk when put away. Off for throwaway runs
#: (the examples' checks), which then just start fresh.
PERSIST = True

#: session → workflow key → its live kernel.
_LIVE: Dict[str, Dict[str, Kernel]] = {}
_GUARD = threading.Lock()


def _snapshot_path(session_id: str, key: str) -> str:
    """Where a put-away kernel lives: core's session folder at this path, and
    the app's own fields beside it in ``<path>.json``."""
    import os
    from .engine import RESULT_CACHE_DIR, _session_token
    name = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
    return os.path.join(RESULT_CACHE_DIR, _session_token(session_id), "kernels", name)


def _save(session_id: str, s: Kernel) -> bool:
    """Put a kernel away on disk: its workflow, outputs and all."""
    import os
    if not PERSIST:
        return False
    path = _snapshot_path(session_id, s.key)
    with s.lock:
        try:
            text = json.dumps({"key": s.key, "declarations": s.declarations,
                               "problems": s.problems, "ids": s.ids,
                               "doc": s.doc, "version": s.version})
            report = s.k.save(path, outputs=True)
        except Exception as exc:
            print(f"  kernel '{s.key}' not saved: {exc}")
            return False
    if not report.get("exact", True):
        # What core couldn't keep exactly loads as needing a run, never lost.
        print(f"  kernel '{s.key}': saved; not kept exactly: {report.get('steps')}")
    tmp = path + ".json.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path + ".json")
    return True


def _restore(session_id: str, key: str, declarations: Dict[str, Any]) -> Optional[Kernel]:
    """A saved kernel, brought back as it was; None when there is none (or it
    was saved with other resources, or core can no longer read it)."""
    import os
    from .catalog import catalog
    path = _snapshot_path(session_id, key)
    if not PERSIST or not os.path.exists(path + ".json"):
        return None
    try:
        with open(path + ".json", encoding="utf-8") as fh:
            blob = json.load(fh)
        if blob.get("key") != key or blob.get("declarations") != declarations:
            return None
        k = CoreKernel.load(path, catalog())
    except Exception as exc:
        print(f"  kernel '{key}' not restored, starting fresh: {exc}")
        return None
    return Kernel(key, k, dict(declarations), problems=blob.get("problems") or {},
                  ids=blob.get("ids") or {}, doc=blob.get("doc"),
                  version=int(blob.get("version") or 0))


def _put_away(session_id: str, key: str) -> Dict[str, Any]:
    """The app's fields of a put-away kernel (its ``<path>.json``), or {}."""
    import os
    path = _snapshot_path(session_id, key) + ".json"
    if not PERSIST or not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            blob = json.load(fh)
    except (OSError, ValueError):
        return {}
    return blob if blob.get("key") == key else {}


def _cull_idle(now: float) -> None:
    """Save and free kernels nobody has used for IDLE_SECONDS. Holds _GUARD."""
    for session_id, live in list(_LIVE.items()):
        for key, s in list(live.items()):
            if now - s.last_used > IDLE_SECONDS and s.lock.acquire(blocking=False):
                try:
                    _save(session_id, s)
                    del live[key]
                finally:
                    s.lock.release()
        if not live:
            del _LIVE[session_id]


def _kernel_for(session_id: str, key: str, declarations: Dict[str, Any]) -> Kernel:
    """The live kernel for *key* in this session: kept, restored from disk, or
    new — putting away the least recently used one when the session is full."""
    import time
    from .catalog import catalog
    now = time.monotonic()
    cat = catalog()
    # A resource's `meta` (its notes, colour: spec 017 REQ-RES-020) never
    # changes how it is built, so editing it must not rebuild the kernel.
    declarations = {n: {k: v for k, v in d.items() if k != "meta"} if isinstance(d, dict) else d
                    for n, d in declarations.items()}
    with _GUARD:
        _cull_idle(now)
        live = _LIVE.setdefault(session_id, {})
        s = live.get(key)
        # Never rebuilt mid-run: the run would go on in a kernel nobody sees.
        if s is not None and s.declarations != declarations and not s.running:
            # Resources changed: a kernel is built around its resources.
            del live[key]
            s = None
        if s is not None and s.k.catalog is not cat and not s.running:
            # A tool was declared since: a kernel's catalog is fixed, so the
            # steps move to a new kernel with the new catalog (outputs aren't kept).
            s.k = CoreKernel.from_json(s.k.to_json(), cat)
        if s is None:
            # Put away the least recently used — never one that's mid-run
            # (the session goes over the cap until it finishes).
            for oldest in sorted(live, key=lambda k: live[k].last_used):
                if len(live) < MAX_LIVE:
                    break
                victim = live[oldest]
                if victim.lock.acquire(blocking=False):
                    try:
                        _save(session_id, victim)
                        del live[oldest]
                    finally:
                        victim.lock.release()
            s = _restore(session_id, key, declarations)
            if s is None:
                s = Kernel(key, CoreKernel(cat), dict(declarations))
                _define_resources(s)
            live[key] = s
        s.last_used = now
        return s


def save_all() -> None:
    """Put every live kernel away (the server is stopping)."""
    with _GUARD:
        for session_id, live in _LIVE.items():
            for s in live.values():
                _save(session_id, s)
    from . import core2
    for session_id, key in list(_V2):     # a 2.0 kernel's folder written out (k.flush())
        core2.close(session_id, key)


def forget(session_id: str) -> None:
    """Drop a session's live kernels, unsaved (tests; a session that ends)."""
    from . import core2
    with _GUARD:
        _LIVE.pop(session_id, None)
    for sid, key in [k for k in _V2 if k[0] == session_id]:
        core2.close(sid, key, discard=True)
        del _V2[(sid, key)]


import atexit as _atexit  # noqa: E402
_atexit.register(save_all)


def _define_resources(s: Kernel) -> None:
    """Every declared resource, defined once — before any step that uses one."""
    from .resources import ResourceError, resolve
    for name, declaration in s.declarations.items():
        try:
            cls, settings = resolve(name, declaration)
            s.k.define(name, cls, **settings)
        except (ResourceError, TypeError) as exc:
            s.problems[f'res["{name}"]'] = str(exc)


# ─────────────────────────────────────────────────────────────────────────────
# Declaring
# ─────────────────────────────────────────────────────────────────────────────

_NOT_LITERAL = object()


def _literal_value(formula: str) -> Any:
    """`=[1, 2]`, `={"x": 1}`, `=7`, `="text"` → the value; else _NOT_LITERAL."""
    import ast
    try:
        return ast.literal_eval(formula[1:].strip())
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return _NOT_LITERAL


def operation_for(formula: str, declarations: Dict[str, Any], cat) -> Operation:
    """A formula in core's syntax → the operation the kernel stores, read by
    core (core_migration.md §6, D1). What it means is core's check when it's
    assigned. Raises core's ``FormulaError``, or :class:`GridStepError` for a
    resource the workflow doesn't declare (the declarations are the app's)."""
    from .operation_formula import operation_of, read, resources_of

    for name in resources_of(formula):
        if name not in declarations:
            known = ", ".join(f'res["{n}"]' for n in declarations) or "none yet"
            raise GridStepError(
                f'no resource named "{name}" in this workflow (its resources: {known}). '
                "Add it to the workflow's resources first"
            )
    return operation_of(read(formula), cat)


def _declared(s: Kernel, name: str) -> Optional[Any]:
    return s.k.step(name) if name in s.k else None


def sync(s: Kernel, steps: List[Dict[str, Any]]) -> None:
    """Make the kernel's steps match *steps* (``[{id, name, formula}]``, in order).

    An unchanged step is left alone, so its output stays current; a changed
    one is re-declared and core marks it — and what reads it — stale. A step
    the app no longer has is removed; a moved one is moved.
    """
    from .operation_formula import FormulaError, is_canonical, not_a_step

    names = [str(step["name"]) for step in steps]
    # Renamed in the app (same id, new name): rename in core, which keeps the
    # step's output — a rename is not a recompute.
    for step in steps:
        sid, name = step.get("id"), str(step["name"])
        old = s.ids.get(sid) if sid else None
        if old and old != name and old in s.k and name not in s.k:
            try:
                s.k.rename(old, name)
            except (KeyError, ValueError):
                continue
            if old in s.problems:
                s.problems[name] = s.problems.pop(old)
    s.ids = {step.get("id"): str(step["name"]) for step in steps if step.get("id")}
    # Gone from the app: remove, last first, so readers go before what they read.
    for name in reversed([st.name for st in s.k.steps]):
        if name not in names:
            try:
                del s.k[name]
            except (KeyError, ValueError):
                continue
            s.problems.pop(name, None)

    for position, step in enumerate(steps):
        name = str(step["name"])
        formula = (step.get("formula") or "").strip()
        if formula and not formula.startswith("="):
            formula = "=" + formula
        s.problems.pop(name, None)
        operation: Any = None                      # the empty step, `k[name] = None`
        if formula and formula != "=":
            literal = _literal_value(formula)
            if literal is not _NOT_LITERAL:
                operation = literal
            elif not is_canonical(formula):
                s.problems[name] = not_a_step(formula)
            else:
                try:
                    operation = operation_for(formula, s.declarations, s.k.catalog)
                except (FormulaError, GridStepError) as exc:
                    s.problems[name] = str(exc)
        try:
            _declare(s, position, name, operation)
        except (TypeError, ValueError) as exc:
            # Core refuses some formulas when the step is assigned, not when
            # it's read (a second step given by position, say): that step
            # carries the reason and is the empty step; the others go on.
            s.problems[name] = str(exc)
            _declare(s, position, name, None)


def sync_groups(s: Kernel, groups: Optional[List[Dict[str, Any]]]) -> Dict[str, str]:
    """Make core's stages match the app's *groups* (``[{name, steps}]``), after
    :func:`sync`. ``None`` leaves them as they are. Returns group → why core
    refused it; core's membership (``k.stages``) is what :func:`group_summary`
    reports back, so an insert, move or delete core resolved is what's saved.
    """
    if groups is None:
        return {}
    want: Dict[str, List[str]] = {}
    for g in groups:
        members = [str(n) for n in g.get("steps") or [] if str(n) in s.k]
        if g.get("name") and members:
            want[str(g["name"])] = members
    for name, members in s.k.stages.items():
        if want.get(name) != members:
            s.k.unstage(name)
    refused: Dict[str, str] = {}
    for name, members in want.items():
        if s.k.stages.get(name) != members:
            try:
                s.k.stage(name, first=members[0], last=members[-1])
            except (KeyError, ValueError) as exc:
                refused[name] = str(exc).strip("'\"")
    return refused


def group_summary(s: Kernel, refused: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """Each group as core has it, in workflow order: its steps, its state as
    one step, which of its steps need a run (``k.stage_status``); then any
    group core refused, with why."""
    out = []
    for name in s.k.stages:
        status = s.k.stage_status(name)
        out.append({"name": name, "steps": list(status["steps"]), "state": status["state"],
                    "needs_run": _plain(status["needs_run"])})
    out += [{"name": n, "steps": [], "state": "invalid", "problem": p}
            for n, p in (refused or {}).items()]
    return out


def _declare(s: Kernel, position: int, name: str, operation: Any) -> None:
    """Declare *name* at *position*, unless core already has exactly it there."""
    current = _declared(s, name)
    if current is not None:
        same = (current.spec.literal == {"value": operation} if not isinstance(operation, Operation)
                else current.spec.literal is None and current.spec.operation == operation.to_dict())
        if not same or current.state == "invalid":
            s.k[name] = operation                  # re-checked: a read may resolve now
    elif position < len(s.k.steps):
        s.k.insert(position, name, operation)
    else:
        s.k[name] = operation
    order = [st.name for st in s.k.steps]
    if order.index(name) != position and position < len(order):
        s.k.move(name, position)


# ─────────────────────────────────────────────────────────────────────────────
# Running
# ─────────────────────────────────────────────────────────────────────────────

def _upstream(s: Kernel, name: str) -> List[str]:
    """*name* and every step it reads, directly or not."""
    seen: List[str] = []

    def walk(step: str) -> None:
        if step in seen or step not in s.k:
            return
        seen.append(step)
        operation = s.k.step(step).operation
        for read in (operation.reads if operation is not None else ()):
            walk(read)

    walk(name)
    return seen


def _plain(value: Any) -> Any:
    """*value* as JSON: core's problems and numpy scalars as text or numbers."""
    return json.loads(json.dumps(value, default=str))


def _view_key(*parts: Any) -> str:
    """Changes whenever what :func:`view` returns for a step would."""
    return hashlib.sha1(json.dumps(parts, default=str).encode()).hexdigest()[:12]


def summary(s: Kernel) -> Dict[str, dict]:
    """Every step's state, for the UI: core's state, why it's stale, problems,
    and a ``view_key`` that changes when the step's view does (its state, data
    version, formula or plan), so the UI fetches a view only then."""
    out: Dict[str, dict] = {}
    # A step whose input is stale stays completed (core's SM rule); core
    # still says it needs a run, and why: "read stale 's'".
    needs = s.k.needs_run()
    for step in s.k.steps:
        problems = [str(p) for p in step.problems]
        if step.name in s.problems:
            problems.insert(0, s.problems[step.name])
        status = "invalid" if step.name in s.problems else step.state
        reader_reason = needs.get(step.name) if status == "completed" else None
        out[step.name] = {
            "status": status,
            "stale_reason": step.output.stale_reason or reader_reason,
            "problems": problems,
            # What core runs: the verb it decided and the bindings it wrote.
            "formula": step.formula or None,
            "view_key": _view_key(status, step.output.version, step.formula, step.plan, problems),
        }
    for name, problem in s.problems.items():
        out.setdefault(name, {"status": "invalid", "stale_reason": None, "problems": [problem],
                              "view_key": _view_key("invalid", problem)})
    return out


def view(session_id: str, key: str, name: str, start: int = 0, stop: int = 50) -> Optional[Dict[str, Any]]:
    """A page of step *name* as the grid draws it, from core's ``k.view``, run
    or not (dev_plan/126 R5, R6): every cell with its state (``pending``,
    ``known``, ``failed``, ``stale``, ``absent``), type, error and row id ``#``;
    the step's state, problems and plan (rows, columns, types, or why they're
    unknown). Core's ``#`` lineage columns are left out, as in ``/api/data``.

    ``None`` when the workflow has no live kernel or no such step: the UI
    syncs first.
    """
    if (session_id, key) in _V2:
        from . import core2
        return core2.view(session_id, key, name, start, stop)
    from .cell_types import cell
    with _GUARD:
        s = _LIVE.get(session_id, {}).get(key)
    if s is None:
        return None
    held = _hold(s)
    try:
        if name in s.problems:
            return {"step": name, "state": "invalid", "summary": s.problems[name],
                    "problems": [s.problems[name]], "plan": None, "columns": [],
                    "row_count": None, "window": None, "cells": []}
        try:
            step = s.k.step(name)
        except KeyError:
            return None
        v = s.k.view(name, (start, stop))
        columns = [c for c in v["columns"] if not str(c["name"]).startswith("#")]
        cells = []
        for row in v["rows"]:
            for column in columns:
                found = row["cells"].get(column["name"], {})
                out = cell(int(row["position"]), str(column["name"]), found.get("value"), preview=False)
                out.update(state=found.get("state"), type=found.get("type"), id=_plain(row["#"]))
                if found.get("error"):
                    out["error"] = str(found["error"])
                cells.append(out)
        return {
            "step": name, "state": v["state"], "summary": v["summary"],
            "bindings": _bindings(s.k, name, columns),
            "problems": [str(p) for p in step.problems],
            "plan": _plain(step.plan),
            "columns": [{"name": str(c["name"]), "type": c.get("type")} for c in columns],
            "row_count": _plain(v["row_count"]), "window": _plain(v.get("window")),
            "cells": cells,
            "running": name in s.running,
        }
    finally:
        if held:
            s.lock.release()


def _bindings(k: Any, name: str, columns: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Which step and columns give each of step *name*'s parameters, as core
    binds them (``k.cell(…)["inputs"]``): by name, by type, or as written.
    Core knows once the step's inputs have run, even if *name* hasn't; it
    gives nothing when nothing upstream has run, or when more than one column
    fits (then its problem proposes one). Empty when it doesn't say.
    """
    if not columns:
        return {}
    try:
        inputs = k.cell(name, 0, columns[0]["name"]).get("inputs") or []
    except Exception:          # no row 0 yet, or core can't say: nothing to draw
        return {}
    return {
        str(i["argument"]): {"step": str(i["step"]), "columns": [str(c) for c in i.get("columns") or []]}
        for i in inputs if i.get("argument") and i.get("step")
    }


def _group_members(s: Kernel, group: str) -> List[str]:
    """Group *group*'s steps, refusing to run it when a step it reads from
    outside has never run: a group runs only its own steps (dev_plan/141 §3.4),
    so it never runs that step for you."""
    if group not in s.k.stages:
        raise GridStepError(f"no group '{group}'")
    members = s.k.stages[group]
    outside = []
    for n in members:
        operation = s.k.step(n).operation
        for read in (operation.reads if operation is not None else ()):
            if read not in members and read not in outside and s.k.step(read).state == "staged":
                outside.append(read)
    if outside:
        names = ", ".join(f"'{n}'" for n in outside)
        raise GridStepError(f"group '{group}' reads {names}, which has never run: run it first")
    return members


def run_step(session_id: str, key: str, steps: List[Dict[str, Any]], name: Optional[str],
             declarations: Optional[Dict[str, Any]],
             live: Callable[[str, Any], Any], store: Callable[[Any], str],
             force: bool = False, group: Optional[str] = None,
             groups: Optional[List[Dict[str, Any]]] = None) -> Tuple[str, dict]:
    """Run step *name* of the session's workflow. Returns ``(output_ref, metrics)``.

    *store(frame)* saves an output and returns its ref; *live(name, decl)* is a
    resource's live object. Inputs that never ran run first; their refs are
    reported under ``metrics["outputs"]`` so the UI can show them too. A step
    already current is left as it is unless *force* (core 1.0.3).

    With *group*, its steps run in order, each on what its inputs show, and
    nothing outside it runs; the output is the group's last step's.

    *steps* None: the workflow is the one the server owns (dev_plan/142 A1),
    with its own resources and groups; nothing is synced from the request.
    """
    doc = None
    if steps is None:
        doc = _doc_of(session_id, key)
        if doc is None:
            raise GridStepError(f"workflow {key!r} isn't open")
        declarations = doc.get("resources") or {}
    s = _kernel_for(session_id, key, declarations or {})
    with s.lock:
        if doc is None:
            sync(s, steps)
            refused = sync_groups(s, groups)
        else:
            refused = {}
        members = _group_members(s, group) if group else None
        name = members[-1] if members else name
        for n in members or [name]:
            if n in s.problems:
                raise GridStepError(s.problems[n])
            step = _declared(s, n)
            if step is None or (step.literal is None and step.operation is None):
                raise GridStepError(f"step '{n}' has no formula to run")
            if step.problems:
                raise GridStepError("; ".join(str(p) for p in step.problems))

        upstream = members or _upstream(s, name)
        needed = {r for n in upstream for r in (s.k.step(n).operation.resources
                                                 if s.k.step(n).operation is not None else ())}
        # From here until it ends, reads of this workflow answer at once and a
        # sync is queued (dev_plan/138 N1).
        s.running = list(upstream)
        try:
            try:
                for res in needed:
                    s.k.resources.attach(res, live(res, s.declarations[res]))
            except Exception as exc:
                raise GridStepError(str(exc)) from exc

            before = {n: s.k.step(n).output.version for n in upstream}
            try:
                with s.guard:
                    s.run_thread = threading.get_ident()
                for n in members or [name]:
                    s.k.run(n, fresh=not members, force=force)
                with s.guard:
                    s.run_thread = None
            except RunCancelled:
                raise RunCancelledError(f"Run of '{name}' stopped: what hadn't finished keeps what it had before") from None
            except Exception as exc:
                raise GridStepError(str(exc)) from exc
            ran = [n for n in upstream if s.k.step(n).output.version != before[n] or n == name
                   or (force and members is not None)]
            for n in ran:
                output = s.k.step(n).output
                if output.meta.get("verb") == "source" and len(output.failed):
                    # One call, so one unit: if it failed there is no output to show.
                    raise GridStepError(str(output.failed.iloc[0].get("error", "the tool failed")))
            outputs = {n: store(s.k.step(n).data) for n in ran}

            from .engine import values
            step = s.k.step(name)
            frame = values(step.data)
            metrics = {
                "rows": len(frame),
                "columns": [str(c) for c in frame.columns],
                **_engine_metrics(step.spec.operation, step, step.output),
            }
        finally:
            with s.guard:
                s.run_thread = None
            s.running = []
            # Edits made during the run, now: what's reported below includes them.
            _apply_pending(s)
        metrics["steps"] = summary(s)
        metrics["groups"] = group_summary(s, refused)
        first = [n for n in reversed(ran) if n != name]
        if first:
            metrics["also_ran"] = first
            metrics["outputs"] = {k: outputs[k] for k in first}
        return outputs[name], metrics


def sync_only(session_id: str, key: str, steps: List[Dict[str, Any]],
              declarations: Optional[Dict[str, Any]],
              store: Optional[Callable[[Any], str]] = None,
              groups: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Declare the app's steps without running anything.

    What the UI calls after an edit (which later steps are now stale?) and
    when a workflow becomes active (its kernel may come back from disk). With
    *store*, a step the kernel has an output for but the UI sent no ref for —
    a reopened workflow — has its output stored, and its ref returned, so the
    UI shows it without anything re-running.

    Returns ``{"steps": every step's state, "outputs": {name: ref},
    "groups": each group as core has it}`` (:func:`group_summary`).
    """
    s = _kernel_for(session_id, key, declarations or {})
    if not _hold(s):
        # A run has the kernel: the edit waits for it to end (latest wins), and
        # the answer is where the steps stand now, at once (dev_plan/138 N1).
        s.pending = (steps, groups)
        return {"steps": summary(s), "outputs": {}, "groups": group_summary(s),
                "busy": True, "running": list(s.running)}
    try:
        sync(s, steps)
        refused = sync_groups(s, groups)
        outputs: Dict[str, str] = {}
        if store is not None:
            for step in steps:
                name = str(step["name"])
                ran = _declared(s, name)
                if step.get("ref") or ran is None or ran.operation is None or name in s.problems:
                    continue
                if ran.state in ("completed", "stale", "failed"):
                    outputs[name] = store(ran.data)
        return {"steps": summary(s), "outputs": outputs, "groups": group_summary(s, refused)}
    finally:
        s.lock.release()


# ─────────────────────────────────────────────────────────────────────────────
# The server owns the workflow (dev_plan/142 A1)
# ─────────────────────────────────────────────────────────────────────────────
#
# A workflow is opened once (a file, a new one, or as the server already has
# it); after that the browser sends edits, one call each, and shows the
# snapshot the server answers. The document is ``workflow_doc``'s; core is
# told it through the same ``sync`` and ``sync_groups`` as before, so what
# core makes of the steps is unchanged.

#: One edit at a time, so two edits can't both read the same document.
_EDIT = threading.Lock()


# A workflow whose document says ``"core": "2.0"`` (core's D71) runs in core
# 2.0 through the adapter (core2.py): the same calls, the same answers; its
# document and version are kept here, its kernel there, which core keeps in
# ``v2_folder`` as it goes (D74; 016 piece 1): opened again, it carries on,
# nothing re-run. Its groups are core's sections (016 piece 2).

#: (session, key) → a 2.0 workflow's ``{"doc", "version", "refused"}``.
_V2: Dict[tuple, Dict[str, Any]] = {}


def v2_folder(session_id: str, key: str) -> Optional[str]:
    """Where core keeps a 2.0 workflow as it goes (D74; 016 piece 1; owner,
    2026-12-26: the server's per-session cache, beside 1.x's put-away
    kernels, not beside the workflow's file); None when nothing is kept."""
    return _snapshot_path(session_id, key) + ".core2" if PERSIST else None


def _is_v2(doc: Optional[Dict[str, Any]]) -> bool:
    from . import core2
    return bool(doc) and doc.get("core") == core2.CORE


def v2_steps(session_id: str, key: str) -> Optional[List[Dict[str, Any]]]:
    """A 2.0 workflow's steps as ``sync`` takes them (``[{id, name,
    formula}]``), for a run; None if *key* isn't a 2.0 workflow here."""
    from . import workflow_doc
    found = _V2.get((session_id, key))
    return None if found is None else workflow_doc.steps_decl(found["doc"])


def _commit_v2(session_id: str, key: str, doc: Dict[str, Any],
               store: Optional[Callable[[Any], str]] = None,
               have: Iterable[str] = ()) -> Dict[str, Any]:
    """``_commit`` for a 2.0 workflow: core told through the adapter, a step
    renamed in the document renamed in core (it keeps its outputs) and its
    readers' text as core rewrote it (016 piece 3), its groups as core's
    sections, kept as core keeps them (016 piece 2)."""
    from . import core2, workflow_doc
    old = _V2.get((session_id, key))
    renames: Dict[str, str] = {}
    if old is not None:
        before = {s["step_id"]: s.get("label") or s["step_id"] for s in old["doc"]["steps"]}
        renames = {before[s["step_id"]]: s.get("label") or s["step_id"]
                   for s in doc["steps"] if s["step_id"] in before}
    shown = set(have)
    steps = [{**s, "ref": s["name"] in shown} for s in workflow_doc.steps_decl(doc)]
    got = core2.sync(session_id, key, steps, doc.get("resources") or {}, store=store, renames=renames)
    rewritten = got.get("rewritten") or {}
    if rewritten:
        doc = {**doc, "steps": [{**st, "formula": "=" + rewritten[st.get("label") or st["step_id"]]}
                                if (st.get("label") or st["step_id"]) in rewritten else st
                                for st in doc["steps"]]}
    groups = core2.sync_sections(session_id, key, workflow_doc.groups_decl(doc))
    entry = {"doc": workflow_doc.adopt_groups(doc, groups),
             "version": (old["version"] if old else 0) + 1, "refused": got["refused"],
             "refused_groups": [g for g in groups if g.get("problem")]}
    _V2[(session_id, key)] = entry
    out = _snapshot_v2(session_id, key)
    if store is not None:
        out["outputs"] = got["outputs"]
    return out


def _snapshot_v2(session_id: str, key: str) -> Dict[str, Any]:
    """A 2.0 workflow as ``_snapshot`` answers: what core refused outright
    (not Python) shown as an invalid step, as ``summary`` does for 1.x."""
    from . import core2
    entry = _V2[(session_id, key)]
    snap = core2.snapshot(session_id, key) or {"steps": {}}
    steps = dict(snap["steps"])
    for name, problem in entry["refused"].items():
        steps.setdefault(name, {"status": "invalid", "stale_reason": None, "problems": [problem],
                                "view_key": _view_key("invalid", problem)})
    return {"version": entry["version"], "workflow": entry["doc"], "steps": steps,
            "groups": snap.get("groups", []) + entry["refused_groups"], "engine": "2.0"}


def _doc_of(session_id: str, key: str) -> Optional[Dict[str, Any]]:
    """The document of workflow *key*, live or put away; None if never opened."""
    if (session_id, key) in _V2:
        return _V2[(session_id, key)]["doc"]
    with _GUARD:
        s = _LIVE.get(session_id, {}).get(key)
    if s is not None:
        return s.doc
    return _put_away(session_id, key).get("doc")


def _commit(session_id: str, key: str, doc: Dict[str, Any],
            store: Optional[Callable[[Any], str]] = None,
            have: Iterable[str] = ()) -> Dict[str, Any]:
    """Make *doc* the workflow: core told, groups as core keeps them, the
    version bumped. During a run core is told when the run ends."""
    from . import workflow_doc
    s = _kernel_for(session_id, key, doc.get("resources") or {})
    if not _hold(s):
        s.doc, s.version = doc, s.version + 1
        s.pending = (workflow_doc.steps_decl(doc), workflow_doc.groups_decl(doc))
        return {**_snapshot(s), "busy": True, "running": list(s.running)}
    try:
        sync(s, workflow_doc.steps_decl(doc))
        refused = sync_groups(s, workflow_doc.groups_decl(doc))
        groups = group_summary(s, refused)
        s.doc, s.version = workflow_doc.adopt_groups(doc, groups), s.version + 1
        out = _snapshot(s, groups)
        if store is not None:
            outputs = {}
            shown = set(have)
            for step in s.k.steps:
                if (step.name in s.problems or step.name in shown
                        or (step.operation is None and step.literal is None)):
                    continue
                if step.state in ("completed", "stale", "failed"):
                    outputs[step.name] = store(step.data)
            out["outputs"] = outputs
        return out
    finally:
        s.lock.release()


def _snapshot(s: Kernel, groups: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    return {"version": s.version, "workflow": s.doc, "steps": summary(s),
            "groups": groups if groups is not None else group_summary(s)}


def open_workflow(session_id: str, key: str, doc: Optional[Dict[str, Any]] = None,
                  store: Optional[Callable[[Any], str]] = None,
                  have: Iterable[str] = ()) -> Dict[str, Any]:
    """Open workflow *key*: *doc* as given (a file opened, a new workflow), or,
    without one, as the server has it (a new empty one if it has none).

    With *store*, every step the kernel has data for — except those named in
    *have*, which the UI shows already — has it stored and its ref returned
    under ``outputs``, so the UI shows it without a run.
    """
    from . import workflow_doc
    with _EDIT:
        if doc is not None:
            doc = workflow_doc.normal({**doc, "id": doc.get("id") or key})
        else:
            doc = _doc_of(session_id, key) or workflow_doc.new(key)
        if _is_v2(doc):
            return _commit_v2(session_id, key, doc, store, have)
        if (session_id, key) in _V2:        # the same key, now a 1.x workflow
            from . import core2
            core2.close(session_id, key, discard=True)
            del _V2[(session_id, key)]
        return _commit(session_id, key, doc, store, have)


def edit_workflow(session_id: str, key: str, edits: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Apply *edits* to workflow *key*, all or none, and answer its snapshot.
    ``workflow_doc.EditError`` when one can't apply or it isn't open."""
    from . import workflow_doc
    with _EDIT:
        doc = _doc_of(session_id, key)
        if doc is None:
            raise workflow_doc.EditError(f"workflow {key!r} isn't open")
        if not edits:                    # nothing changed: where it stands, same version
            return snapshot(session_id, key)
        doc = workflow_doc.apply(doc, edits)
        if (session_id, key) in _V2:
            return _commit_v2(session_id, key, doc)
        return _commit(session_id, key, doc)


def snapshot(session_id: str, key: str) -> Optional[Dict[str, Any]]:
    """Workflow *key* as the server has it, or None if it was never opened."""
    if (session_id, key) in _V2:
        return _snapshot_v2(session_id, key)
    doc = _doc_of(session_id, key)
    if doc is None:
        return None
    s = _kernel_for(session_id, key, doc.get("resources") or {})
    if not _hold(s):
        return {**_snapshot(s), "busy": True, "running": list(s.running)}
    try:
        return _snapshot(s)
    finally:
        s.lock.release()


def _apply_pending(s: Kernel) -> None:
    """Apply the sync queued during a run, if any. Holds ``s.lock``."""
    pending, s.pending = s.pending, None
    if pending is None:
        return
    steps, groups = pending
    try:
        sync(s, steps)
        sync_groups(s, groups)
    except Exception as exc:          # the next sync reports it
        print(f"  kernel '{s.key}': the edits made during the run weren't applied: {exc}")


def cancel(session_id: str, key: str) -> bool:
    """Stop the workflow's run in progress (``SHIM(core §K23)``, via
    :func:`core_bridge.interrupt`). False when nothing is running. The run's
    request then answers with :class:`RunCancelledError`."""
    with _GUARD:
        s = _LIVE.get(session_id, {}).get(key)
    if s is None:
        return False
    with s.guard:
        return s.run_thread is not None and interrupt(s.run_thread)
