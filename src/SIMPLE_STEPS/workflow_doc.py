"""workflow_doc.py — the workflow as the server holds it (dev_plan/142 A1).

The server owns each open workflow: the browser sends one edit at a time and
shows what the server answers. The document is the saved file's own shape
(``PipelineFile``, as the UI reads it), so opening a file is taking it as it
is and saving is writing it back::

    {"id", "name", "created_at", "meta", "resources",
     "groups": [{"name", "steps": [step ids], "meta"}],
     "steps": [{"step_id", "label", "formula", "config"?, "meta"?}],
     ...sections this app doesn't edit, kept as they are}

A step is addressed by its id, so a rename never loses it. The label is the
step's name in core. Edits are plain dicts, ``{"op": …, …}``:

    step.add       index, step
    step.remove    id
    step.move      id, index
    step.set       id, and any of label, formula, config, meta (meta merges;
                   a key set to None is removed)
    group.set      name, steps (ids), meta?   — makes or replaces a group
    group.remove   name
    group.rename   name, to
    resource.set   name, declaration
    resource.remove name
    workflow.set   any of name, meta (meta merges)

Each function here is pure: a document in, a new document out. What core
makes of the steps is :mod:`kernels`' (``sync``, ``sync_groups``).
"""

from __future__ import annotations

import copy
import re
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

Doc = Dict[str, Any]
Edit = Dict[str, Any]

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class EditError(ValueError):
    """An edit that can't apply to the document, with the reason."""


def new(key: str, name: Optional[str] = None) -> Doc:
    """An empty workflow called *name* (its key when not given)."""
    return {"id": key, "name": name or key, "created_at": _now(), "steps": []}


def normal(doc: Doc) -> Doc:
    """*doc* as the server keeps it: a copy, with the parts every edit expects.

    Steps keep exactly the fields given; runtime fields a browser may send
    (``status``, ``outputRefId``, …) are not the document's, and are dropped.
    """
    out = copy.deepcopy(dict(doc))
    out.setdefault("steps", [])
    out["steps"] = [_step(s) for s in out["steps"]]
    ids = [s["step_id"] for s in out["steps"]]
    if len(set(ids)) != len(ids):
        raise EditError("two steps have the same id")
    if not isinstance(out.get("groups", []), list):
        raise EditError("groups is a list")
    sections = out.pop("sections", None)        # core's 2.0 file (D71): {name: [step names]}
    if isinstance(sections, dict) and not out.get("groups"):
        by_label = {s.get("label") or s["step_id"]: s["step_id"] for s in out["steps"]}
        out["groups"] = [{"name": n, "steps": [by_label[x] for x in members if x in by_label]}
                         for n, members in sections.items()]
    return out


def apply(doc: Doc, edits: Iterable[Edit]) -> Doc:
    """*doc* with *edits* applied in order: all of them, or none (EditError)."""
    out = copy.deepcopy(doc)
    for edit in edits:
        op = edit.get("op") if isinstance(edit, dict) else None
        fn = _OPS.get(op)
        if fn is None:
            raise EditError(f"no edit {op!r}: they are {', '.join(sorted(_OPS))}")
        fn(out, edit)
    return out


# ── what core is told ──────────────────────────────────────────────────────

def steps_decl(doc: Doc) -> List[Dict[str, Any]]:
    """The steps as ``kernels.sync`` takes them: ``[{id, name, formula}]``."""
    return [{"id": s["step_id"], "name": s.get("label") or s["step_id"],
             "formula": s.get("formula") or ""} for s in doc["steps"]]


def groups_decl(doc: Doc) -> List[Dict[str, Any]]:
    """The groups as ``kernels.sync_groups`` takes them: steps by name."""
    label = {s["step_id"]: s.get("label") or s["step_id"] for s in doc["steps"]}
    return [{"name": g["name"], "steps": [label[i] for i in g.get("steps", []) if i in label]}
            for g in doc.get("groups") or []]


def adopt_groups(doc: Doc, core_groups: Iterable[Dict[str, Any]]) -> Doc:
    """*doc* with each group's steps as core has them after the edit.

    Core keeps a group consecutive through inserts, moves and removals
    (``k.stages``), so which steps are in it is core's answer, not the
    edit's; a group core no longer has is gone. Colour and notes are kept.
    """
    out = copy.deepcopy(doc)
    by_label = {s.get("label") or s["step_id"]: s["step_id"] for s in out["steps"]}
    core_groups = list(core_groups)
    refused = {g["name"] for g in core_groups if g.get("problem")}
    core = {g["name"]: g for g in core_groups if not g.get("problem")}
    kept = []
    for g in out.get("groups") or []:
        c = core.get(g["name"])
        if c is None:
            if g["name"] in refused and g.get("steps"):
                kept.append(g)          # refused by core: kept, so its problem shows
            continue
        ids = [by_label[n] for n in c.get("steps", []) if n in by_label]
        if ids:
            kept.append({**g, "steps": ids})
    if kept or "groups" in out:
        out["groups"] = kept
    return out


def to_file(doc: Doc, *, file_id: Optional[str] = None, name: Optional[str] = None) -> Doc:
    """*doc* as a saved file: its id and name as given, stamped now."""
    out = copy.deepcopy(doc)
    if file_id:
        out["id"] = file_id
    if name:
        out["name"] = name
    out.setdefault("created_at", _now())
    out["updated_at"] = _now()
    if not out.get("groups"):
        out.pop("groups", None)
    return out


# ── the edits ──────────────────────────────────────────────────────────────

def _step_add(doc: Doc, e: Edit) -> None:
    step = _step(e.get("step"))
    if _find(doc, step["step_id"], missing_ok=True) is not None:
        raise EditError(f"a step with id {step['step_id']!r} exists")
    _check_label(doc, step.get("label"), None)
    index = _index(e, len(doc["steps"]))
    doc["steps"].insert(index, step)


def _step_remove(doc: Doc, e: Edit) -> None:
    i = _find(doc, e.get("id"))
    sid = doc["steps"].pop(i)["step_id"]
    for g in doc.get("groups") or []:
        g["steps"] = [x for x in g.get("steps", []) if x != sid]


def _step_move(doc: Doc, e: Edit) -> None:
    i = _find(doc, e.get("id"))
    step = doc["steps"].pop(i)
    doc["steps"].insert(_index(e, len(doc["steps"])), step)


def _step_set(doc: Doc, e: Edit) -> None:
    i = _find(doc, e.get("id"))
    step = doc["steps"][i]
    if "label" in e:
        _check_label(doc, e["label"], step["step_id"])
        step["label"] = str(e["label"])
    if "formula" in e:
        step["formula"] = str(e["formula"] or "")
    if "config" in e:
        step["config"] = dict(e["config"] or {})
    if "meta" in e:
        step["meta"] = _merged(step.get("meta"), e["meta"])
        if not step["meta"]:
            step.pop("meta")


def _group_set(doc: Doc, e: Edit) -> None:
    name = _group_name(e.get("name"))
    ids = [str(x) for x in e.get("steps") or []]
    for x in ids:
        _find(doc, x)
    groups = doc.setdefault("groups", [])
    taken = {x for g in groups if g["name"] != name for x in g.get("steps", [])}
    clash = [x for x in ids if x in taken]
    if clash:
        raise EditError(f"step {clash[0]!r} is already in a group; a step is in one group")
    order = [s["step_id"] for s in doc["steps"]]
    ids.sort(key=order.index)
    existing = next((g for g in groups if g["name"] == name), None)
    group = {"name": name, "steps": ids}
    meta = _merged((existing or {}).get("meta"), e.get("meta") or {})
    if meta:
        group["meta"] = meta
    if existing is not None:
        groups[groups.index(existing)] = group
    else:
        groups.append(group)
        groups.sort(key=lambda g: min((order.index(x) for x in g["steps"]), default=len(order)))


def _group_remove(doc: Doc, e: Edit) -> None:
    groups = doc.get("groups") or []
    _group_index(groups, e.get("name"))
    doc["groups"] = [g for g in groups if g["name"] != e.get("name")]


def _group_rename(doc: Doc, e: Edit) -> None:
    groups = doc.get("groups") or []
    i = _group_index(groups, e.get("name"))
    to = _group_name(e.get("to"))
    if any(g["name"] == to for g in groups) and to != e.get("name"):
        raise EditError(f"a group called {to!r} exists")
    groups[i]["name"] = to


def _resource_set(doc: Doc, e: Edit) -> None:
    name = str(e.get("name") or "")
    if not _NAME.match(name):
        raise EditError(f"{name!r} can't name a resource: use letters, digits and _")
    doc.setdefault("resources", {})[name] = copy.deepcopy(e.get("declaration"))


def _resource_remove(doc: Doc, e: Edit) -> None:
    resources = doc.get("resources") or {}
    if e.get("name") not in resources:
        raise EditError(f"no resource {e.get('name')!r}")
    del resources[e["name"]]


def _workflow_set(doc: Doc, e: Edit) -> None:
    if "name" in e:
        if not str(e["name"] or "").strip():
            raise EditError("a workflow's name can't be empty")
        doc["name"] = str(e["name"]).strip()
    if "meta" in e:
        doc["meta"] = _merged(doc.get("meta"), e["meta"])


_OPS = {
    "step.add": _step_add, "step.remove": _step_remove, "step.move": _step_move,
    "step.set": _step_set, "group.set": _group_set, "group.remove": _group_remove,
    "group.rename": _group_rename, "resource.set": _resource_set,
    "resource.remove": _resource_remove, "workflow.set": _workflow_set,
}


# ── helpers ────────────────────────────────────────────────────────────────

_STEP_FIELDS = ("step_id", "label", "formula", "config", "meta", "operation_id")


def _step(s: Any) -> Dict[str, Any]:
    if not isinstance(s, dict) or not s.get("step_id"):
        raise EditError("a step needs a step_id")
    return {k: copy.deepcopy(s[k]) for k in _STEP_FIELDS if k in s}


def _find(doc: Doc, sid: Any, missing_ok: bool = False) -> Optional[int]:
    for i, s in enumerate(doc["steps"]):
        if s["step_id"] == sid:
            return i
    if missing_ok:
        return None
    raise EditError(f"no step with id {sid!r}")


def _index(e: Edit, size: int) -> int:
    index = e.get("index", size)
    if not isinstance(index, int) or isinstance(index, bool) or not 0 <= index <= size:
        raise EditError(f"index {index!r} is outside 0..{size}")
    return index


def _check_label(doc: Doc, label: Any, own: Optional[str]) -> None:
    if label is None:
        return
    if any((s.get("label") or s["step_id"]) == label and s["step_id"] != own for s in doc["steps"]):
        raise EditError(f"a step is already called {label!r}")


def _group_name(name: Any) -> str:
    name = str(name or "").strip()
    if not name:
        raise EditError("a group needs a name")
    return name


def _group_index(groups: List[Dict[str, Any]], name: Any) -> int:
    for i, g in enumerate(groups):
        if g["name"] == name:
            return i
    raise EditError(f"no group {name!r}")


def _merged(old: Any, changes: Any) -> Dict[str, Any]:
    out = dict(old or {})
    for k, v in dict(changes or {}).items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
