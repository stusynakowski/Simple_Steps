"""
example_apps.py — the shipped examples, built from core's (dev_plan/142;
owner, 2026-12-22: one copy of each workflow, core's, and the app checked
against it).

Every example workflow, its tools, resource types and ready-made resources
are core's (``simple_steps_core.examples``), imported. An example's
``app.py`` is one call::

    app = core_app(["table-tools", "all-orchestrations"], project="basic",
                   title="Basic: core verbs and data manipulation")

Its workflows are written, in core 2.0's saved form (``"core": "2.0"``), to
``~/.simple-steps/examples/<project>/projects/<project>/`` when it starts:
outside the package, so an installed copy never has to be writable.

:func:`check` is how we know the UI gives core's results: each workflow
loaded, opened, every step run and read back through the routes the UI
calls, and handed to core's ``examples.compare``.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .application import App

#: Where example workspaces are written.
HOME = Path.home() / ".simple-steps" / "examples"


def _unique(items: Iterable[Any]) -> List[Any]:
    return list({id(x): x for x in items}.values())


def _doc(name: str, steps: Iterable[tuple], resources: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return {"format_version": 2, "core": "2.0", "id": name, "name": name, "meta": {},
            **({"resources": resources} if resources else {}),
            "steps": [{"name": n, "expression": e} for n, e in steps]}


# ── three workflows core doesn't hold yet (016, "At v2.0.0a1" A6), made from
#    core's parts in core 2.0's syntax; each goes once core holds it ────────

def _mistakes() -> Dict[str, Any]:
    """Every mistake core lists (``mistakes.cases``), as written wrong, after
    the good steps they read: each goes wrong the way its case says."""
    from simple_steps_core import examples
    from simple_steps_core.examples.mistakes import cases
    return {"doc": _doc("mistakes", [*cases.SOURCES, *((c.id, c.bad) for c in cases.CASES)]),
            "tools": examples.get("corrected").tools, "types": (), "loaded": None,
            "expect": {c.id: c.kind for c in cases.CASES}}


def _all_examples() -> Dict[str, Any]:
    """One workflow over several examples' tools and resources."""
    from simple_steps_core import examples
    from simple_steps_core.examples.basic import tools as basic
    from simple_steps_core.examples.dummy_llm import tools as llm
    tools = [t for n in ("table-tools", "all-orchestrations", "resources", "rich-cells", "table-filter-chart")
             for t in examples.get(n).tools] + [basic.add_n]
    doc = _doc("all-examples", [
        ("readings", """to_rows[mod.source()](data='{"city": ["SF", "NYC", "LA", "SF"], "n": [1, 4, 2, 3]}')"""),
        ("score", 'scale[mod.map(), mod.name(to="score")](wf["readings"])'),
        ("scored", 'zip_(wf["readings"], wf["score"])'),
        ("big", 'is_big[mod.filter()](wf["scored"])'),
        ("regions", 'enrich[mod.map(), mod.name(to="region")](wf["big"], db=res["db"])'),
        ("texts", 'mod.rename(columns={"city": "text"})(wf["big"])'),
        ("summaries", 'summarize[mod.map(), mod.name(to="summary")](wf["texts"], llm=res["llm"])'),
        ("total_n", 'add_n[mod.collapse(initial=0)](wf["big"])'),
        ("swatches", 'swatch[mod.map(), mod.name(to="swatch")](wf["big"])'),
        ("chart", 'bar_chart[mod.collapse()](wf["big"])'),
    ], {"db": {"source": "defined", "type": "FakeDB", "settings": {}},
        "llm": {"source": "defined", "type": "FakeLLM", "settings": {"model": "main-1"}}})
    return {"doc": doc, "tools": _unique(tools), "types": llm.TYPES, "loaded": None, "expect": None}


def _local_llm() -> Dict[str, Any]:
    """A real model: the ready-made ``res["local_llm"]``, offered only when
    Ollama runs with the model (``OLLAMA_MODEL``, ``OLLAMA_HOST``)."""
    from simple_steps_core import examples
    from simple_steps_core.examples.dummy_llm import tools as llm
    doc = _doc("local-llm", [
        ("notes", """to_rows[mod.source()](data='{"text": ["The quick brown fox jumps over the lazy dog.", """
                  """"Simple Steps composes Python tools the way a spreadsheet composes formulas."]}')"""),
        ("summaries", 'summarize[mod.map()](wf["notes"], llm=res["local_llm"])'),
        ("hello", 'res["local_llm"].complete[mod.source()](prompt="Reply with exactly one word: hello")'),
    ], {"local_llm": {"source": "loaded", "type": "OllamaLLM", "overrides": {}}})
    return {"doc": doc, "tools": examples.get("resources").tools, "types": llm.TYPES,
            "loaded": llm.ready_made(), "expect": None, "needs_model": True}


#: name → how to make it: the workflows not (yet) in core's examples.
EXTRAS = {"mistakes": _mistakes, "all-examples": _all_examples, "local-llm": _local_llm}


@functools.cache
def _parts(name: str) -> Dict[str, Any]:
    """Workflow *name*'s saved form, tools, resource types and ready-made
    resources: core's example, or one of :data:`EXTRAS`."""
    from simple_steps_core import examples
    if name in EXTRAS:
        return EXTRAS[name]()
    e = examples.get(name)
    return {"doc": examples.saved(name), "tools": e.tools, "types": e.types,
            "loaded": e.loaded() if e.loaded else None, "expect": None}


def write_workflows(names: Iterable[str], folder: Path) -> None:
    """Workflows *names* as files in *folder*, each rewritten only when its
    source changed."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        path = folder / f"{name}.simple-steps-workflow"
        text = json.dumps(_parts(name)["doc"], indent=2) + "\n"
        if not path.exists() or path.read_text() != text:
            path.write_text(text)


def core_app(names: Iterable[str], *, project: str, title: str) -> App:
    """An App offering workflows *names* (core's examples, or :data:`EXTRAS`):
    their tools, resource types and ready-made resources, their workflows in
    project *project*."""
    names = list(names)
    found = [_parts(name) for name in names]
    workspace = HOME / project
    write_workflows(names, workspace / "projects" / project)
    return App(
        tools=_unique(t for p in found for t in p["tools"]),
        resources=_unique(c for p in found for c in p["types"]),
        loaded={k: v for p in found if p["loaded"] for k, v in p["loaded"].items()},
        workspace=str(workspace),
        title=title,
    )


# ── the check: the UI's routes give core's results ─────────────────────────

def _shown(cell: Dict[str, Any]) -> Any:
    """A cell as the grid shows it: a known value; a typed one withheld, by
    its type (an image's summary, not its pixels); else its state and why."""
    from simple_steps_core import examples
    if cell["state"] != "known":
        return {"state": cell["state"], "why": cell.get("error")}
    if cell.get("cell_type") and cell["value"] is None:
        return {examples.WITHHELD: cell["cell_type"]}
    return cell["value"]


#: what a mistake's case kind looks like on its step
_KIND = {"refused": "invalid", "fails": "failed", "warns": "completed"}


def _differs(name: str, got: Dict[str, Any]) -> List[str]:
    """How *got* differs from what workflow *name* should give: core's record;
    for :data:`EXTRAS`, each mistake as its case says and the good steps
    completed, or (all-examples, local-llm) every step completed."""
    from simple_steps_core import examples
    if name not in EXTRAS:
        return list(examples.compare(name, got))
    expect = _parts(name).get("expect") or {}
    found = [f"{step}: {s['status']}, should be {_KIND.get(expect.get(step), 'completed')}"
             for step, s in got.items() if s["status"] != _KIND.get(expect.get(step), "completed")]
    known = KNOWN.get(name, [])
    return [d for d in found if d not in known] + [f"no longer differs: {k}" for k in known if k not in found]


#: differences known exactly, each with why; the check fails if one goes or
#: another appears. Core's case kinds came from 1.x (016 A6).
KNOWN: Dict[str, List[str]] = {
    # core's case says "refused"; core 2.0 runs it and fails the gap's row (R12)
    "mistakes": ["nullable_column: failed, should be invalid"],
}


def model_missing() -> str:
    """Why local-llm can't run here ("" when it can): no Ollama, or not the model."""
    from simple_steps_core.examples.dummy_llm import tools as llm
    ok, why = llm.ollama_available()
    return "" if ok else why


class _Answer:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def json(self) -> Any:
        return json.loads(self._body or b"null")


class _Browser:
    """The app served on a free local port, asked over HTTP as the browser
    asks it (its session cookie kept), with nothing but the standard library."""

    def __init__(self, app: App) -> None:
        import http.cookiejar
        import socket
        import threading
        import time
        import urllib.request

        import uvicorn

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self._server = uvicorn.Server(uvicorn.Config(app.api, host="127.0.0.1", port=port,
                                                     log_level="warning"))
        threading.Thread(target=self._server.run, daemon=True).start()
        while not self._server.started:
            time.sleep(0.05)
        self._base = f"http://127.0.0.1:{port}"
        self._open = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())).open

    def _ask(self, request: Any) -> _Answer:
        import urllib.error
        try:
            with self._open(request, timeout=600) as r:
                return _Answer(r.read())
        except urllib.error.HTTPError as e:     # a refusal still answers, in JSON
            return _Answer(e.read())

    def get(self, path: str, params: Dict[str, Any] | None = None) -> _Answer:
        import urllib.parse
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        return self._ask(f"{self._base}{urllib.parse.quote(path)}{query}")

    def post(self, path: str, json: Any) -> _Answer:
        import json as _json
        import urllib.request
        return self._ask(urllib.request.Request(
            f"{self._base}{path}", data=_json.dumps(json).encode(),
            headers={"Content-Type": "application/json"}, method="POST"))

    def close(self) -> None:
        self._server.should_exit = True


def check(app: App, project: str) -> Dict[str, List[str]]:
    """Each workflow of *project* through *app*'s routes as the UI uses them
    (served on a local port; listed and loaded from the project, opened, every
    step run, each read back with ``/api/view``), compared with core's record:
    name → what differs ([] when it agrees)."""
    client = _Browser(app)
    try:
        return _check(client, project)
    finally:
        client.close()


def _check(client: Any, project: str) -> Dict[str, List[str]]:
    found: Dict[str, List[str]] = {}
    for listed in client.get(f"/api/projects/{project}/pipelines").json():
        name = listed["id"]
        if name == "local-llm" and model_missing():
            continue                                # a real model: checked only where one runs
        served = client.get(f"/api/projects/{project}/pipelines/{name}").json()
        # what the browser sends: the file's own sections kept, steps as it holds them
        kept = {k: v for k, v in served.items()
                if k not in ("id", "name", "created_at", "meta", "resources", "groups", "steps", "updated_at")}
        doc = {**kept, "id": served["id"], "name": served["name"],
               **({"resources": served["resources"]} if served.get("resources") else {}),
               "steps": [{"step_id": s["step_id"], "label": s["label"], "formula": s["formula"]}
                         for s in served["steps"]]}
        key = f"check-{project}-{name}"
        opened = client.post("/api/workflow/open", json={"workflow_key": key, "workflow": doc}).json()
        for step in doc["steps"]:
            client.post("/api/run", json={"workflow_key": key, "step_id": step["step_id"],
                                          "operation_id": "", "config": {}})
        got = {}
        for label, state in client.get("/api/workflow", params={"workflow_key": key}).json()["steps"].items():
            view = client.get("/api/view", params={"workflow_key": key, "step": label,
                                                   "offset": 0, "limit": 10**6}).json()
            columns = [c["name"] for c in view["columns"]]
            rows: Dict[int, Dict[str, Any]] = {}
            for cell in view["cells"]:
                rows.setdefault(cell["row_id"], {})[cell["column_id"]] = cell
            got[label] = {"status": state["status"], "columns": columns,
                          "rows": [[_shown(rows[r][c]) for c in columns] for r in sorted(rows)]}
        differs = [str(d) for d in _differs(name, got)]
        if opened.get("engine") != "2.0":
            differs.insert(0, "didn't open in core 2.0")
        found[name] = differs
    return found
