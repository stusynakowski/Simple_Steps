from fastapi import FastAPI, HTTPException, Body, Depends, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
import pandas as pd
import traceback as tb_module

from .models import (
    OperationDefinition,
    StepRunRequest,
    StepRunResponse,
    WorkflowSyncRequest,
    DataViewRequest,
    ProjectInfo,
    PipelineFile,
)
from .engine import run_operation, get_dataframe, get_value, values
from .kernels import RunCancelledError
from .file_manager import (
    list_projects, create_project, delete_project,
    list_pipelines, load_pipeline, save_pipeline, delete_pipeline,
    PipelineExistsError,
    PROJECTS_DIR,
    WORKSPACE_ROOT,
)
from .agent.routes import router as agent_router
from . import workspace_state
from .session import get_session_id
import sys
import os

# ── The App this process serves (application.py) ─────────────────────────────
# The one built by `python app.py`, or the one the workspace's app.py builds
# (`simple-steps` in that folder), or None. Tools come only from the App's
# `tools=[…]` and the standard set (operations.py); nothing in the workspace is
# imported as code (docs/how-simple-steps-works.md §7, item 1).

_PKG_DIR = os.path.dirname(__file__)
_WORKSPACE = os.path.abspath(WORKSPACE_ROOT)

from .application import load_app as _load_app
_APP = _load_app(_WORKSPACE)
if _APP is not None and _APP.freeze:
    # Served to others: no tool can be added once the server is up.
    from .catalog import freeze as _freeze_catalog
    _freeze_catalog()


# --- App Initialize ---
app = FastAPI(
    title=_APP.title if _APP is not None else "Simple Steps Backend",
    description="Orchestrates data operations defined by developers"
)

# --- Agent Router ---
app.include_router(agent_router)

# --- Formula Parser API ---
@app.post("/api/parse_formula")
def api_parse_formula(payload: dict = Body(...)):
    """A formula as the UI needs it: its tool, whether it is valid and why
    not, core's operation, and the step editor's parts
    (``operation_formula.describe``)."""
    from .operation_formula import describe
    return describe(payload.get("formula", ""))


@app.post("/api/format_formula")
def api_format_formula(payload: dict = Body(...)):
    """The step editor's parts (see ``operation_formula.to_parts``) written as a
    formula in core's syntax, with that formula parsed — so the editor and the
    formula bar update from one answer. 400 with the reason if the parts don't
    make a valid step."""
    from .operation_formula import FormulaError, describe, format_parts
    try:
        formula = format_parts(payload.get("parts") or {})
    except FormulaError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"formula": formula, "parsed": describe(formula)}


@app.post("/api/v2/expression")
def api_v2_expression(payload: dict = Body(...), session_id: str = Depends(get_session_id)):
    """A step's expression in core 2.0's syntax for the step editor
    (dev_plan/144 E1, E2): ``text`` as typed, or the editor's ``parts`` (as
    this answered them, one changed), for step ``step`` of workflow
    ``workflow_key``. Core reads it, prints it and checks it; nothing is
    recorded (core2.expression)."""
    from . import core2
    from .engine import _normalize_session_id
    return core2.expression(_normalize_session_id(session_id), payload.get("workflow_key"),
                            text=payload.get("text"), parts=payload.get("parts"),
                            step=payload.get("step"))


@app.post("/api/infer_verb")
def api_infer_verb(
    payload: dict = Body(...),
    session_id: str = Depends(get_session_id),
):
    """The shape verb core would pick for the step editor's *parts*, and why.

    ``input_ref`` is the input step's output reference, when it has run: core
    then also reads its columns (``'acc' is not a column but 'n' is`` →
    collapse). ``resources`` is the workflow's declarations, for bound tools.
    """
    from .engine import get_value
    from .grid_runner import infer_verb_for
    upstream = None
    ref = payload.get("input_ref")
    if ref:
        try:
            upstream = get_value(ref, session_id=session_id)
        except Exception:
            upstream = None             # not run in this session: infer from the tool alone
    verb, why = infer_verb_for(payload.get("parts") or {}, upstream, payload.get("resources"))
    return {"verb": verb, "why": why, "used_data": upstream is not None}
# --- Middleware ---
# Allow any localhost port so multiple Simple Steps instances can co-exist
# (Streamlit-style port auto-increment means we may run on :8001, :8002, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Session bootstrap ---
@app.get("/api/session")
async def session_ping(session_id: str = Depends(get_session_id)):
    """
    Idempotent endpoint that ensures the caller has a session cookie.

    The frontend hits this once on app boot; if no ``ss_session`` cookie
    is present, the dependency mints one and sets it on the response.
    Subsequent requests carry the cookie automatically.

    The session ID itself is **not** returned in the body — it lives only
    in the HttpOnly cookie so client JS cannot read or spoof it.  We do
    expose a stable hash prefix (``session_token``) for diagnostics so
    logs / dev tools can show "which session am I" without leaking the
    full identifier.
    """
    return {
        "ok": True,
        "session_token": session_id[:8],  # first 8 hex chars, for debugging only
    }


# --- 0. Workspace Info ---
@app.get("/api/workspace")
def workspace_info():
    """
    Returns information about the current workspace root and what was
    discovered at startup.  The frontend uses this for the sidebar
    header and diagnostics.
    """
    # Count projects and pipelines
    project_count = 0
    pipeline_count = 0
    project_names = []
    if os.path.isdir(PROJECTS_DIR):
        for entry in sorted(os.listdir(PROJECTS_DIR)):
            full = os.path.join(PROJECTS_DIR, entry)
            if os.path.isdir(full):
                project_count += 1
                project_names.append(entry)
                pipeline_count += sum(
                    1
                    for f in os.listdir(full)
                    if f.endswith(".simple-steps-workflow") or f.endswith(".json")
                )

    return {
        "workspace_root": _WORKSPACE,
        "name": os.path.basename(_WORKSPACE.rstrip(os.sep)) or _WORKSPACE,
        "projects_dir": os.path.abspath(PROJECTS_DIR),
        "project_count": project_count,
        "pipeline_count": pipeline_count,
        "project_names": project_names,
        "has_manifest": os.path.isfile(os.path.join(_WORKSPACE, "simple_steps.toml")),
        # Multi-workspace chrome (Phase A): recent list lives in
        # ``~/.simple_steps/state.json`` and is *not* workspace-relative.
        "recent_workspaces": workspace_state.get_recent_workspaces(),
    }


class OpenWorkspaceRequest(BaseModel):
    path: str


@app.post("/api/workspace/open")
def workspace_open(body: OpenWorkspaceRequest):
    """
    Record ``path`` as the active workspace in ``~/.simple_steps/state.json``
    and push it to the front of the recents list.

    M0 caveat: backend modules (`file_manager`, …)
    captured ``WORKSPACE_ROOT`` at import time, so switching workspaces
    *fully* requires restarting the backend process.  This endpoint returns
    ``requires_restart: true`` so the frontend can prompt the user.

    M1 will replace this with per-request workspace resolution and the flag
    will go away.
    """
    target = os.path.abspath(os.path.expanduser(body.path))
    if not os.path.isdir(target):
        raise HTTPException(status_code=404, detail=f"Not a directory: {target}")

    state = workspace_state.record_workspace_opened(target)

    return {
        "ok": True,
        "workspace": target,
        "requires_restart": target != _WORKSPACE,
        "recent_workspaces": state.get("recent_workspaces", []),
    }


# --- 0a. File Tree (IDE-like workspace browser) ---

# Directories / patterns to skip when listing workspace files
_SKIP_DIRS = {
    "__pycache__", ".git", "node_modules", ".venv", "venv", ".tox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build",
    ".egg-info", ".eggs", "*.egg-info",
}
_SKIP_PREFIXES = (".", "__pycache__")


def _in_workspace(path: str) -> tuple:
    """``(workspace root, target)`` for *path*, relative to the workspace, or
    403 when it leads outside: symlinks resolved, and compared by path
    components, so a sibling folder (``../ws2`` for workspace ``ws``) is out."""
    base = os.path.realpath(_WORKSPACE)
    target = os.path.realpath(os.path.join(base, path))
    if os.path.commonpath([base, target]) != base:
        raise HTTPException(status_code=403, detail="Path outside workspace")
    return base, target

@app.get("/api/files")
def api_list_files(path: str = ""):
    """
    Return a directory listing relative to the workspace root.
    Each entry has: name, type ("file" | "directory"), path (relative).
    Pass ``?path=subdir`` to list a subdirectory.
    """
    base, target = _in_workspace(path)
    if not os.path.isdir(target):
        raise HTTPException(status_code=404, detail="Directory not found")

    entries = []
    try:
        for name in sorted(os.listdir(target), key=lambda n: (not os.path.isdir(os.path.join(target, n)), n.lower())):
            if name in _SKIP_DIRS or name.startswith("."):
                continue
            full = os.path.join(target, name)
            rel = os.path.relpath(full, base)
            if name.endswith(".egg-info"):
                continue
            is_dir = os.path.isdir(full)
            entry_type = "directory" if is_dir else "file"
            # ── Phase A.3: tag pipeline files so the FileTree can render
            # them with a distinct glyph and open them as workflow tabs
            # instead of generic editor tabs.
            kind = entry_type
            if not is_dir and name.endswith((".simple-steps-workflow", ".json")):
                # Only treat top-level project files as pipelines — anything
                # nested inside a project folder also qualifies.  We detect
                # this by checking that the entry is *under* projects/.
                rel_norm = rel.replace(os.sep, "/")
                if rel_norm.startswith("projects/") or rel_norm == "projects":
                    kind = "pipeline"
            entries.append({"name": name, "type": entry_type, "kind": kind, "path": rel})
    except PermissionError:
        raise HTTPException(status_code=403, detail="Permission denied")

    return {
        "workspace_root": base,
        "relative_path": path or ".",
        "entries": entries,
    }


@app.get("/api/files/read")
def api_read_file(path: str):
    """
    Read the contents of a file relative to the workspace root.
    Returns the text content (capped at 1 MB for safety).
    """
    _, target = _in_workspace(path)
    if not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="File not found")

    try:
        size = os.path.getsize(target)
        if size > 1_048_576:  # 1 MB
            return {"path": path, "content": None, "truncated": True, "size": size,
                    "error": "File too large to display (>1 MB)"}
        with open(target, "r", errors="replace") as f:
            content = f.read()
        return {"path": path, "content": content, "size": size}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


class FileWriteRequest(BaseModel):
    path: str
    content: str


@app.post("/api/files/write")
def api_write_file(body: FileWriteRequest):
    """
    Write text content to a file relative to the workspace root.
    Creates parent directories if needed. Refuses writes larger than 1 MB.
    """
    _, target = _in_workspace(body.path)

    encoded_size = len(body.content.encode("utf-8"))
    if encoded_size > 1_048_576:
        raise HTTPException(status_code=413, detail="File too large to save (>1 MB)")

    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(body.content)
        return {
            "path": body.path,
            "size": encoded_size,
            "saved": True,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


#: The largest file an upload may send.
UPLOAD_LIMIT = 200 * 1024 * 1024


@app.put("/api/files/upload")
async def api_upload_file(request: Request, path: str, overwrite: bool = False):
    """
    Save the request body, as is, to *path* in the workspace: the Explorer's
    upload. Any file type. 409 if the file exists and *overwrite* is false.
    """
    _, target = _in_workspace(path)
    if os.path.isdir(target):
        raise HTTPException(status_code=409, detail=f"{path} is a folder")
    if os.path.exists(target) and not overwrite:
        raise HTTPException(status_code=409, detail=f"{path} already exists")
    if int(request.headers.get("content-length") or 0) > UPLOAD_LIMIT:
        raise HTTPException(status_code=413, detail="File too large to upload (>200 MB)")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    partial = target + ".uploading"
    size = 0
    try:
        with open(partial, "wb") as f:
            async for chunk in request.stream():
                size += len(chunk)
                if size > UPLOAD_LIMIT:
                    raise HTTPException(status_code=413, detail="File too large to upload (>200 MB)")
                f.write(chunk)
        os.replace(partial, target)
    finally:
        if os.path.exists(partial):
            os.remove(partial)
    return {"path": path, "size": size, "saved": True}


@app.get("/api/files/download")
def api_download_file(path: str):
    """A workspace file, sent as an attachment: the Explorer's download."""
    _, target = _in_workspace(path)
    if not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(target, filename=os.path.basename(target))


# --- 1. Dynamic Discovery ---
@app.get("/api/operations", response_model=List[OperationDefinition])
def list_operations():
    """
    The app's tools, as the palette and the step editor show them
    (``catalog.palette``, from the catalog's ``describe()``).
    """
    from .catalog import palette
    return palette()


@app.get("/api/modifiers")
def list_modifiers():
    """Core's verb vocabulary — every shape verb and execution modifier with
    its class, row rule and typed settings. Served straight from the catalog's
    ``describe()`` so the UI's Orchestration control cannot drift from what
    core runs.
    """
    from .catalog import modifiers
    return {"modifiers": modifiers()}


@app.get("/api/resources")
def list_resource_types():
    """The resource types this app declared (``@simple_step_resource``), each
    with its literal settings, its bound tools (methods marked
    ``@simple_step_tool`` only) and its base types. Served from the catalog's
    ``describe()`` so a type reads the same here as in core.
    """
    from .catalog import catalog
    return dict(sorted(catalog().describe()["resource_types"].items()))


@app.get("/api/environment")
def get_environment():
    """Everything a workflow in this app can use — its tools (the app's and
    core's built-ins) with typed parameters and return types, its resource
    types and its ready-made resources — for the Environment explorer
    (spec 013). Built from core's catalog; see :mod:`.environment`."""
    from .environment import describe_environment
    return describe_environment()


@app.get("/api/resources/loaded")
def list_loaded_resources():
    """The ready-made resources this deployment provides: each one's type, its
    settings (never one read from the environment — those appear only as
    ``env:NAME``), and which settings users may not change.
    """
    from .resources import loaded_info
    return loaded_info()


class _ResourceDeclaration(BaseModel):
    name: str
    definition: str


@app.post("/api/resources/declare")
def declare_resource(payload: _ResourceDeclaration):
    """Check a resource definition, ``Claude(model="…")``, and return the
    declaration the workflow saves in its ``resources`` section. Nothing is
    built: the live object is made when a step first uses it.
    """
    from .resources import ResourceError, declare
    try:
        return {"name": payload.name.strip(),
                "declaration": declare(payload.name, payload.definition)}
    except ResourceError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


class _ResourceLive(BaseModel):
    name: str
    declaration: Dict[str, Any]


class _ResourcesLive(BaseModel):
    resources: Dict[str, Dict[str, Any]] = {}


@app.post("/api/resources/load")
def load_resource(payload: _ResourceLive, session_id: str = Depends(get_session_id)):
    """Build a resource's live object now, in this session, rather than on a
    step's first use (spec 017 REQ-RES-009). Steps then share it."""
    from .resources import ResourceError, live_resource
    try:
        live_resource(session_id, payload.name, payload.declaration)
    except ResourceError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"name": payload.name, "loaded": True}


@app.post("/api/resources/clear")
def clear_resource(payload: _ResourceLive, session_id: str = Depends(get_session_id)):
    """Drop this session's live object for one resource; its declaration stays,
    and the next use or Load builds a new one (spec 017 REQ-RES-009)."""
    from .resources import drop_resource
    drop_resource(session_id, payload.name)
    return {"name": payload.name, "loaded": False}


@app.post("/api/resources/status")
def resources_status(payload: _ResourcesLive, session_id: str = Depends(get_session_id)):
    """Which of a workflow's resources have a live object in this session
    (spec 017 REQ-RES-011): ``{name: true | false}``, or the reason it can't be
    built, ``{name: "…"}``."""
    from .resources import ResourceError, is_live
    out: Dict[str, Any] = {}
    for name, declaration in payload.resources.items():
        try:
            out[name] = is_live(session_id, name, declaration)
        except ResourceError as exc:
            out[name] = str(exc)
    return out


# --- 1.5 Project / Pipeline Management ---

# Projects (folders)
@app.get("/api/projects", response_model=List[ProjectInfo])
def get_projects():
    """List all project folders with their pipeline filenames."""
    return list_projects()

@app.post("/api/projects", response_model=ProjectInfo)
def create_new_project(body: dict = Body(...)):
    """Create a new project folder."""
    name = body.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=422, detail="name is required")
    return create_project(name)

@app.delete("/api/projects/{project_id}")
def remove_project(project_id: str):
    """Delete an entire project folder and all its pipelines."""
    if not delete_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"status": "deleted"}

# Pipelines (files inside a project folder)
@app.get("/api/projects/{project_id}/pipelines", response_model=List[PipelineFile])
def get_pipelines(project_id: str):
    """List all pipeline definitions in a project."""
    return list_pipelines(project_id)

@app.get("/api/projects/{project_id}/pipelines/{pipeline_id}")
def get_pipeline(project_id: str, pipeline_id: str):
    """Load a single pipeline definition, with each step in the shape the UI
    hydrates from (see ``StepConfig.ui_dict``)."""
    pipeline = load_pipeline(project_id, pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return {**pipeline.model_dump(), "steps": [s.ui_dict() for s in pipeline.steps]}

@app.post("/api/projects/{project_id}/pipelines", response_model=PipelineFile)
def upsert_pipeline(project_id: str, pipeline: PipelineFile, overwrite: bool = True):
    """Create or overwrite a pipeline file inside a project.

    ``?overwrite=false`` makes it create-only: a workflow whose name maps to
    an existing file is refused with 409 rather than silently replaced.
    """
    try:
        return save_pipeline(project_id, pipeline, overwrite=overwrite)
    except PipelineExistsError as e:
        raise HTTPException(status_code=409, detail={
            "code": "workflow_exists",
            "message": str(e),
            "project_id": e.project_id,
            "pipeline_id": e.pipeline_id,
        })
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

@app.delete("/api/projects/{project_id}/pipelines/{pipeline_id}")
def remove_pipeline(project_id: str, pipeline_id: str):
    """Delete a single pipeline file."""
    if not delete_pipeline(project_id, pipeline_id):
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return {"status": "deleted"}


# --- 2. Step Execution (Command) ---
@app.post("/api/run", response_model=StepRunResponse)
async def execute_step(
    payload: StepRunRequest,
    session_id: str = Depends(get_session_id),
):
    """
    Executes a single step.

    Receives: the step's formula, and its workflow (every step's formula)
    Returns:  New Output Reference ID

    Session isolation: ``session_id`` is resolved from the ``ss_session``
    HttpOnly cookie via :func:`SIMPLE_STEPS.session.get_session_id`.  All
    DataFrames produced by this run are stored under that session's
    bucket; references created in another session cannot be read here.
    """
    import asyncio as _asyncio
    from . import kernels as _kernels
    from .engine import _normalize_session_id as _sid
    if payload.core == "2.0" or (payload.workflow_key and _kernels.v2_steps(
            _sid(session_id), payload.workflow_key) is not None):
        # a file in core 2.0's syntax (D71), said here or opened so: core2.py
        return await _run_core2(payload, session_id)
    try:
        # Run the (synchronous) engine in a thread so it doesn't block the
        # event loop — this allows SSE progress streams to flow concurrently.
        loop = _asyncio.get_event_loop()
        out_ref, metrics = await loop.run_in_executor(None, lambda: run_operation(
            payload.formula,
            step_id=payload.step_id,
            session_id=session_id,
            result_store=payload.result_store,
            resources=payload.resources,
            workflow_key=payload.workflow_key,
            workflow_steps=payload.workflow_steps,
            step_map=payload.step_map,
            workflow_groups=payload.workflow_groups,
            group=payload.group,
            force=payload.force,
        ))

        
        return StepRunResponse(
            status="success",
            output_ref_id=out_ref,
            metrics=metrics
        )
    except RunCancelledError as e:
        # Stopped by /api/run/cancel: not a failure, so no traceback.
        print(f"■ {e}")
        return JSONResponse(status_code=409, content={
            "detail": str(e), "error_type": "RunCancelled", "step_id": payload.step_id})
    except Exception as e:
        # Return structured error with traceback for frontend log panel
        error_tb = tb_module.format_exc()
        print(f"❌ Step execution failed: {e}")
        print(error_tb)
        return JSONResponse(
            status_code=400,
            content={
                "detail": str(e),
                "error_type": type(e).__name__,
                "traceback": error_tb,
                "step_id": payload.step_id,
            }
        )

async def _run_core2(payload: StepRunRequest, session_id: str):
    """``/api/run`` for a workflow in core 2.0's syntax: run in core 2.0
    through the adapter (core2.run_step, core's messages), answered in the
    same shape: the workflow as the request gives it, or as the server owns it
    (A1); ``force`` runs it again (core's ``Refresh``); ``group`` runs that
    section's steps only (core's ``RunSection``, 016 piece 2)."""
    import asyncio as _asyncio

    from . import core2, kernels
    from .engine import _normalize_session_id, save_dataframe
    if not payload.workflow_key or (payload.step_id is None and payload.group is None):
        return JSONResponse(status_code=400, content={
            "detail": "core 2.0 runs a step or a section of a workflow: workflow_key, and step_id or group",
            "error_type": "Core2", "step_id": payload.step_id})
    steps = payload.workflow_steps or kernels.v2_steps(
        _normalize_session_id(session_id), payload.workflow_key) or []
    name = next((str(s.get("name")) for s in steps if s.get("id") == payload.step_id), payload.step_id)
    try:
        loop = _asyncio.get_event_loop()
        ref, metrics = await loop.run_in_executor(None, lambda: core2.run_step(
            _normalize_session_id(session_id), payload.workflow_key, name, steps, payload.resources,
            store=lambda frame: save_dataframe(frame, session_id=session_id), force=payload.force,
            section=payload.group))
        return StepRunResponse(status="success", output_ref_id=ref, metrics=metrics)
    except ValueError as e:                          # core said why it can't run
        return JSONResponse(status_code=400, content={
            "detail": str(e), "error_type": "Core2", "step_id": payload.step_id})


@app.post("/api/run/cancel")
def cancel_run(payload: dict = Body(...), session_id: str = Depends(get_session_id)):
    """Stop the workflow's run in progress (``{"workflow_key": …}``). The run's
    own request then answers 409, ``error_type: "RunCancelled"``; the steps it
    hadn't finished are staged, their partial results dropped (dev_plan/138 N2,
    ``SHIM(core §K23)``). ``{"cancelled": false}`` when nothing was running."""
    from . import kernels
    from .engine import _normalize_session_id
    return {"cancelled": kernels.cancel(_normalize_session_id(session_id),
                                        str(payload.get("workflow_key") or ""))}


@app.post("/api/workflow/sync")
def sync_workflow(
    payload: WorkflowSyncRequest,
    session_id: str = Depends(get_session_id),
):
    """Declare the workflow's steps in the session's core workflow, running
    nothing; returns every step's state, and refs for outputs the UI doesn't
    have yet. Called after an edit, so the UI can mark later steps out of date,
    and when a workflow becomes active, so a reopened one shows its saved
    outputs (kernels.py, dev_plan/124 phase 2).
    """
    from . import kernels
    from .engine import _normalize_session_id, save_dataframe
    if payload.core == "2.0":                       # a file in core 2.0's syntax (D71): core2.py
        from . import core2
        try:
            return core2.sync(_normalize_session_id(session_id), payload.workflow_key,
                              payload.workflow_steps, payload.resources,
                              store=lambda frame: save_dataframe(frame, session_id=session_id))
        except Exception as e:
            return JSONResponse(status_code=400, content={"detail": str(e)})
    try:
        return kernels.sync_only(
            _normalize_session_id(session_id), payload.workflow_key, payload.workflow_steps,
            payload.resources,
            store=lambda frame: save_dataframe(frame, session_id=session_id),
            groups=payload.workflow_groups,
        )
    except Exception as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})


class WorkflowOpenRequest(BaseModel):
    """Open a workflow on the server: *workflow* as given (a file opened, a
    new one), or, without it, as the server already has it."""
    workflow_key: str
    workflow: Optional[Dict[str, Any]] = None
    #: Steps the UI already shows data for: their outputs aren't stored again.
    have: List[str] = []


class WorkflowEditRequest(BaseModel):
    """Edits to a workflow the server owns, applied in order: all or none."""
    workflow_key: str
    edits: List[Dict[str, Any]]


class WorkflowSaveRequest(BaseModel):
    """Write the server's workflow to a file in *project_id*."""
    workflow_key: str
    project_id: str
    name: str
    file_id: Optional[str] = None
    overwrite: bool = True


@app.post("/api/workflow/open")
def open_workflow(payload: WorkflowOpenRequest, session_id: str = Depends(get_session_id)):
    """Open a workflow on the server (dev_plan/142 A1): from here on the server
    owns it, and the UI sends edits. Answers its snapshot: the workflow, each
    step's and group's state, a version, and refs for outputs it already has."""
    from . import kernels, workflow_doc
    from .engine import _normalize_session_id, save_dataframe
    try:
        return kernels.open_workflow(
            _normalize_session_id(session_id), payload.workflow_key, payload.workflow,
            store=lambda frame: save_dataframe(frame, session_id=session_id), have=payload.have)
    except workflow_doc.EditError as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})


@app.post("/api/workflow/edit")
def edit_workflow(payload: WorkflowEditRequest, session_id: str = Depends(get_session_id)):
    """Apply edits to a workflow the server owns; answers its snapshot. An
    edit that can't apply is refused (400, with why) and nothing changes."""
    from . import kernels, workflow_doc
    from .engine import _normalize_session_id
    try:
        return kernels.edit_workflow(_normalize_session_id(session_id), payload.workflow_key,
                                     payload.edits)
    except workflow_doc.EditError as e:
        return JSONResponse(status_code=400, content={"detail": str(e)})


@app.get("/api/workflow")
def get_workflow(workflow_key: str, session_id: str = Depends(get_session_id)):
    """A workflow as the server has it (404 if it was never opened)."""
    from . import kernels
    from .engine import _normalize_session_id
    found = kernels.snapshot(_normalize_session_id(session_id), workflow_key)
    if found is None:
        raise HTTPException(status_code=404, detail=f"workflow {workflow_key!r} isn't open")
    return found


@app.post("/api/workflow/save", response_model=PipelineFile)
def save_workflow(payload: WorkflowSaveRequest, session_id: str = Depends(get_session_id)):
    """Write the server's workflow to a file: the same file a save from the
    UI wrote (``upsert_pipeline``), from what the server owns."""
    from . import kernels, workflow_doc
    from .engine import _normalize_session_id
    from .file_manager import pipeline_slug
    found = kernels.snapshot(_normalize_session_id(session_id), payload.workflow_key)
    if found is None:
        raise HTTPException(status_code=404, detail=f"workflow {payload.workflow_key!r} isn't open")
    file_id = payload.file_id or pipeline_slug(payload.name) or "pipeline"
    saved = workflow_doc.to_file(found["workflow"], file_id=file_id, name=payload.name)
    return upsert_pipeline(payload.project_id, PipelineFile(**saved), overwrite=payload.overwrite)


# --- 2a. Step Progress SSE ---
from .progress import get_progress
from starlette.responses import StreamingResponse
import asyncio, json as _json

@app.get("/api/progress/{step_id}")
async def stream_progress(
    step_id: str,
    session_id: str = Depends(get_session_id),
):
    """
    SSE stream of progress events for a running step.

    Progress trackers are scoped by ``(session_id, step_id)`` — a stream
    opened by one session never receives events from another.
    """
    async def event_generator():
        # Wait briefly for the progress tracker to be registered (the /api/run
        # endpoint starts it in a thread, so there's a small race window).
        prog = None
        for _ in range(10):
            prog = get_progress(session_id, step_id)
            if prog:
                break
            await asyncio.sleep(0.2)
        if not prog:
            yield f"data: {_json.dumps({'done': True})}\n\n"
            return
        loop = asyncio.get_event_loop()
        while True:
            try:
                evt = await loop.run_in_executor(None, lambda: prog.queue.get(timeout=0.5))
            except Exception:
                # No event yet — send a keep-alive comment
                yield ": keepalive\n\n"
                # Check if progress was removed (step finished elsewhere)
                if get_progress(session_id, step_id) is None:
                    yield f"data: {_json.dumps({'done': True})}\n\n"
                    return
                continue
            if evt is None:  # sentinel = done
                yield f"data: {_json.dumps({'done': True})}\n\n"
                return
            yield f"data: {_json.dumps(evt)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

# --- 2b. Settings (Runtime Configuration) ---
from .settings import settings_payload, update_settings

@app.get("/api/settings")
def read_settings():
    """Return current runtime settings, and the step palettes on offer."""
    return settings_payload()

@app.post("/api/settings")
def write_settings(body: dict = Body(...)):
    """
    Update runtime settings. Example:
      POST /api/settings  {"result_store": "parquet"}
      POST /api/settings  {"step_palette": "ocean"}
    """
    try:
        update_settings(**body)
        return settings_payload()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

# --- 3. Data View (Query) ---
@app.get("/api/data/{ref_id}")
def get_data_view(
    ref_id: str,
    offset: int = 0,
    limit: int = 50,
    index: bool = False,
    session_id: str = Depends(get_session_id),
):
    """
    Returns a slice of a step's output for the Frontend Grid as ``Cell[]``:
    its values, or with ``index=true`` also core's ``#`` columns (which input
    row each row came from) for the index grid.

    Session isolation: the ``ref_id`` carries an embedded session token
    (``<token>__<uuid>``).  Lookups that don't match the cookie's session
    return 404 — no information leak about whether the ref exists.
    """
    df = get_dataframe(ref_id, session_id=session_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Data reference expired")
    if not index:
        df = values(df)

    # Slice the dataframe safely
    subset = df.iloc[offset : offset + limit]
    
    cells = []
    
    if subset.empty:
        return []

    # Reset index to ensure we iterate cleanly 0..N within this page
    # In a real app, we might want to keep the original index
    subset_reset = subset.reset_index(drop=True)

    from .cell_types import cell
    for i, row in subset_reset.iterrows():
        # The absolute row index (for pagination context)
        current_row_idx = offset + int(i)
        for col_name, val in row.items():
            # Text and numbers as they are; images, figures, tables and dicts
            # as a typed cell with a summary (cell_types.py).
            cells.append(cell(current_row_idx, str(col_name), val))

    return cells


@app.get("/api/view")
def get_step_view(
    workflow_key: str,
    step: str,
    offset: int = 0,
    limit: int = 50,
    session_id: str = Depends(get_session_id),
):
    """A page of a step as the grid draws it, run or not: each cell with core's
    state (pending, known, failed, stale, absent), type, error and row id
    ``#``, and the step's state, problems and plan (kernels.view). Read from
    the session's live kernel, so a staged step shows its planned shape.
    """
    from . import kernels
    from .engine import _normalize_session_id
    found = kernels.view(_normalize_session_id(session_id), workflow_key, step, offset, offset + limit)
    if found is None:
        raise HTTPException(status_code=404, detail=f"No step {step!r} in workflow {workflow_key!r}: sync first")
    return found


@app.get("/api/cell/{ref_id}")
def get_cell_view(
    ref_id: str,
    row: int,
    column: str,
    session_id: str = Depends(get_session_id),
):
    """One cell's full view — the image at full size, the Plotly figure, the
    whole dict — for the grid's cell viewer. ``/api/data`` sends only a
    summary and a small preview, so a column of images stays cheap.
    """
    from .cell_types import view
    df = get_dataframe(ref_id, session_id=session_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Data reference expired")
    found = 0 <= row < len(df) and column in [str(c) for c in df.columns]
    value = df.iloc[row][[c for c in df.columns if str(c) == column][0]] if found else None
    if not found:
        raise HTTPException(status_code=404, detail=f"No cell at row {row}, column {column!r}")
    return view(value)


@app.get("/api/data-meta/{ref_id}")
def get_data_meta(
    ref_id: str,
    index: bool = False,
    session_id: str = Depends(get_session_id),
):
    """
    Returns lightweight metadata for a result reference.
    Useful for UI orchestration barriers (e.g. waiting for row-count stability)
    and for picking the right renderer (data grid vs. JSON tree).

    Session-scoped — same isolation rules as ``/api/data/{ref_id}``.

    Response shape::

        {"kind": "dataframe", "rows": int, "columns": list[str]}
    """
    df = get_dataframe(ref_id, session_id=session_id)
    if df is None:
        raise HTTPException(status_code=404, detail="Data reference expired")
    if not index:
        df = values(df)

    return {
        "kind": "dataframe",
        "rows": int(len(df)),
        "columns": [str(c) for c in df.columns],
    }


# ── Serve bundled frontend (SPA) ────────────────────────────────────────────
# The built React app lives in the package at SIMPLE_STEPS/frontend_dist/.
# When installed via pip, the dist is bundled into the package.
# This MUST come after all /api/* routes so API takes precedence.

_FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "frontend_dist")

if os.path.isdir(_FRONTEND_DIR):
    from fastapi.responses import FileResponse

    # Serve static assets (JS, CSS, images)
    app.mount(
        "/assets",
        StaticFiles(directory=os.path.join(_FRONTEND_DIR, "assets")),
        name="frontend-assets",
    )

    # SPA fallback: any non-API route serves index.html
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Don't intercept API routes (they're already mounted above)
        if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("openapi"):
            raise HTTPException(status_code=404)
        # A file at the bundle's root (frontend/public: the browser icons) is
        # served as itself; only a bare file name, so nothing outside the bundle.
        root_file = os.path.join(_FRONTEND_DIR, full_path)
        if (full_path and full_path == os.path.basename(full_path)
                and full_path != "index.html" and os.path.isfile(root_file)):
            return FileResponse(root_file)
        # no-cache: the page names this build's hashed assets, so a cached copy
        # keeps loading the previous UI after a rebuild. The assets themselves
        # are content-hashed and may be cached forever.
        return FileResponse(os.path.join(_FRONTEND_DIR, "index.html"),
                            headers={"Cache-Control": "no-cache"})
else:
    @app.get("/")
    async def no_frontend():
        return {
            "message": "Simple Steps API is running. Frontend not bundled.",
            "hint": "Run 'simple-steps-build' to bundle the frontend, or use the Vite dev server at http://localhost:5173",
            "docs": "/docs",
        }


if __name__ == "__main__":
    import uvicorn
    # Use reload=True for dev experience
    uvicorn.run("SIMPLE_STEPS.main:app", host="0.0.0.0", port=8000, reload=True)
