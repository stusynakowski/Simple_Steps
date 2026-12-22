# Simple Steps

<p align="center">
  <img src="photos/simple_steps_cover_photo.png" alt="Simple Steps Cover Photo" width="600">
</p>

<h3 align="center"><i>"Anything a computer does can be broken into simple steps anyone can understand."</i></h3>

## What

Simple Steps is a framework that puts a team's latest software developments in everyone's hands. It's meant to be quick, easy and robust.

It has three parts:

- **A Python library for technical experts.** Add `@simple_step_tool` to a function you've already written, and it becomes a tool anyone on the team can use. Its name, inputs and description are what people see.
- **An app for everyone else.** A linear workflow of steps, each holding a table that works like a spreadsheet: each row is a sample (a file, an image, a document), each column a variable, and each cell holds whatever is meaningful there: a number, a table, an image or a chart. A formula bar shows exactly what each step does, in one line, and clicking a cell shows how it was made.
- **An AI assistant that stays inside the lines.** It suggests steps using only the team's tools, and people accept or reject each one.

Behind the scenes, Simple Steps runs each tool on every row, handles batching, retries and progress, connects to LLMs and databases, and saves every workflow so it can be reopened and run again.

## Why

Every good tech team needs two kinds of experts, and most people are a bit of both:

- **Subject-matter experts** know the subject, the goal and the vision. They're the Steve Jobses: project managers, scientists, analysts and artists who are brilliant but don't write code. An AI can write the code for them, but they have no real way to check that it did the job correctly.
- **Technical experts** know the technical details and the code. They're the Steve Wozniaks: the Rust developers and quiet geniuses whose work not everyone understands. Their code works, but handing it off means building interfaces, servers, APIs and data pipelines that have nothing to do with the code itself. They can't just share the codebase either, because an AI helping someone else might change working code and break it.

Simple Steps is the bridge between them: technical experts keep building tools, and subject-matter experts use those tools to reach their goals, with AI help that everyone can check.

## How

<p align="center">
  <img src="photos/simple_steps_users.svg" alt="Simple Steps drawn as a bridge between two kinds of experts. On the left, technical experts build and test tools. On the bridge sits the Simple Steps app: a formula bar, a grid with one column per step showing file names, image thumbnails, measurements and small charts, a progress bar for running on every row, and an assistant panel with a suggested step and Accept and Reject buttons. On the right, subject-matter experts get results. Caption: tools go in on one side, results come out on the other; the AI suggests steps, people decide." width="800">
</p>

Technical experts add a decorator to the Python functions they've already written, and Simple Steps handles everything else. Subject-matter experts chain those functions into a workflow, in a grid that works like a spreadsheet:

```python
files     = list_files("/study/images")
images    = load_image[mod.map()](wf["files"])
metrics   = measure[mod.map()](wf["images"])
with_meta = join(wf["metrics"], wf["metadata"])
stats     = summarize(wf["with_meta"])
```

Each line says which tool runs, what data it runs on and how it runs. Its result appears straight away as a table, with one row per item, and a cell can hold an image, a chart or a number.

### What makes it different

- **The AI proposes steps; it doesn't improvise.** An assistant can suggest steps, but only with the tools technical experts provided, and only as lines the user can read and then accept or reject. It can't write code, so it can't quietly change how the work gets done.
- **Code gets in only one way.** It comes from the technical experts' package when the app starts. Nothing a user or the AI types is run as Python.
- **Simple Steps handles the difficult parts once, for every tool.** That means running on every row, batching, retries, progress, long jobs, connections to LLMs, databases and models, the interface and the server.
- **Every step is plain Python.** A formula is a valid Python expression that you can read without knowing anything about Simple Steps.

### Built for

Goals that break into a chain of steps over many items, using specialised tools someone has already built. For example:

- measuring 2,000 study images and testing them against patient metadata;
- running an LLM over a folder of contracts;
- pulling metadata from a video library.

More in [Why we are building Simple Steps](docs/why-we-are-building-this.md).

---

## What It Does

You define operations as ordinary Python functions. Simple Steps wraps them in a React UI where users can:

- **Build pipelines** by chaining steps in a visual canvas
- **Wire data** between steps using a formula bar (`=extract_metadata[mod.map()](wf["videos"])`)
- **Run steps** individually or as a full pipeline, seeing live row-by-row output
- **Save and reload** workflows as portable JSON files
- **Export** any workflow as a plain Python script — the formula syntax is valid Python

The formula bar is the single source of truth. The UI controls (dropdowns, parameter fields) just edit the formula — they never hold independent state.

---
## Installation

### From GitHub

```bash
pip install git+https://github.com/stusynakowski/Simple_Steps.git
simple-steps
```

Simple Steps is not on PyPI yet: `pip install simple-steps` finds nothing.
Install from GitHub as above. The PyPI release is ready on the
`pypi-release` branch and parked until known bugs are fixed
([`docs/releases/pypi-parked.md`](docs/releases/pypi-parked.md)).

### Updating an existing install — read this

Between releases the version numbers don't change, so
**a plain `pip install git+...` on a machine that already has them does
nothing** — pip sees the installed copy as satisfying the requirement and keeps
your old code. `pip install --upgrade` does not help either, for the same
reason.

To actually update:

```bash
pip install --upgrade --force-reinstall --no-cache-dir \
  "git+https://github.com/stusynakowski/Simple_Steps.git"
```

Check what you really have — the commit, not the version:

```bash
simple-steps --version
#   simple-steps       0.1.3 (git …)
#   simple-steps-core  1.0.2 (git dbaf4c735ccd)
```

If `simple-steps-core` is older than the one this release pins (`dbaf4c7`,
core 1.0.2), importing fails with *"This version of simple-steps needs a newer
simple-steps-core"*: a stale install, and the force-reinstall above is the
fix. To install exactly one release, pin its tag: `…/Simple_Steps.git@v0.1.3`.

### Running the examples

The examples ship with the package: small ones — `basic/` (core verbs and
data manipulation), `dummy_llm/` (resources), `resource_kinds/` (one resource
of every kind), `plotly_charts/` (charts and rich cells), `image_processing/`,
`agent_demo/` and `bad_examples/` (mistakes and how to fix them) — and a main
example that uses them together. Copy them out and run one, the way you'd run
a Streamlit app:

```bash
pip install "simple-steps @ git+https://github.com/stusynakowski/Simple_Steps.git"
simple-steps --load-examples              # copies them to ./examples
simple-steps run examples/app.py          # the main example; or examples/basic/app.py, …
python examples/runme.py                  # check every workflow through the UI's routes
```

The example workflows are core's (`simple_steps_core.examples`), in core
2.0's syntax, imported rather than copied; `runme.py` checks the UI gives
what core says each step should. See
[`src/SIMPLE_STEPS/examples/README.md`](src/SIMPLE_STEPS/examples/README.md).

`simple-steps run <file>` serves the `App` the file builds, with the file's
folder as the workspace: `--port`, `--host` and `--no-browser` win over any
`app.serve()` call in the file. A file that only defines `@simple_step_tool`
functions gets an `App` of those tools. The same command through the
interpreter is `python -m simple_steps run app.py` (a module name can't hold a
hyphen, so it's `simple_steps`, not `simple-steps`). Plotly comes with the
install, so the chart examples run as they are.

`simple-steps` on its own starts the server for the current folder: it serves
the folder's `app.py` if there is one, else the standard tools.

In this repo the examples live in `src/SIMPLE_STEPS/examples/`, so that the
wheel carries them; `--load-examples` copies whatever that folder holds.


### Prerequisites

- **Python 3.13** — the version Simple Steps is developed and tested on (the
  repo's `.python-version`). It installs on 3.10+, but only 3.13 is tested.
- **Node.js 22 LTS** (20.19+ works) — only needed to develop the frontend or
  rebuild the UI.

### Option A: Use Simple Steps (no local repo checkout)

If you want to use the tool for a project without seeing/cloning the repository, install directly from GitHub:

```bash
python -m pip install "git+https://github.com/stusynakowski/Simple_Steps.git"
```

Optional: pin to a specific tag/release:

```bash
python -m pip install "git+https://github.com/stusynakowski/Simple_Steps.git@v0.1.3"
```

This installs the package into your environment (`site-packages`) and gives you the `simple-steps` CLI without creating a repo folder in your current workspace.

### Option B: Develop Simple Steps (full repo checkout)

If you want to work on the codebase itself:

```bash
git clone --recurse-submodules https://github.com/stusynakowski/Simple_Steps.git
cd Simple_Steps

uv venv --python 3.13        # or: python3.13 -m venv .venv
source .venv/bin/activate   # macOS / Linux
# .venv\Scripts\activate    # Windows

uv pip install -e external/simple-steps-core -e ".[dev]"   # core from the submodule, editable
```

That's it. The package installs the `simple-steps` CLI command and bundles a pre-built copy of the frontend.
`external/simple-steps-core` is read-only here; `python scripts/preflight.py`
checks that the submodule, the pin in `pyproject.toml` and your installed core
agree.

### Option C: Add desktop mode

```bash
pip install -e ".[desktop]"
```

This adds `pywebview`, which lets you run Simple Steps as a native desktop window — no browser required. See [Desktop mode](#desktop-mode-no-browser) below.

### Option D: Add dev tools

```bash
pip install -e ".[dev]"
```

This adds `pytest` and `ruff` for running tests and linting.

### Option E: Add everything

```bash
pip install -e ".[desktop,dev]"
```

### A vs B quick guide

- Choose **Option A** when you only want to use the tool in a project and do not want a local repo checkout.
- Choose **Option B** when you want to develop Simple Steps itself and need full source visibility.

### Recommended two-environment setup (use + dev)

```bash
# 1) Use environment (no repo checkout in your project folders)
conda create -n simple_steps_use python=3.11 -y
conda activate simple_steps_use
python -m pip install "git+https://github.com/stusynakowski/Simple_Steps.git@v0.1.3"

# 2) Dev environment (full repo, editable install)
conda create -n simple_steps_dev python=3.11 -y
conda activate simple_steps_dev
git clone https://github.com/stusynakowski/Simple_Steps.git
cd Simple_Steps
python -m pip install -e ".[desktop,dev]"
```

With this split, your day-to-day usage stays clean, and your development environment stays fully inspectable.

---

## Running Simple Steps

### One command

```bash
simple-steps
```

This starts the backend API **and** serves the frontend UI on a single port. Your browser opens automatically.

```
  ┌─────────────────────────────────────────┐
  │         ⚡ Simple Steps v0.1.3 ⚡        │
  ├─────────────────────────────────────────┤
  │  Backend API: http://127.0.0.1:8000/api  │
  │  Frontend UI: http://127.0.0.1:8000      │
  │  Docs:        http://localhost:8000/docs  │
  └─────────────────────────────────────────┘
```

Open [http://localhost:8000](http://localhost:8000) to use the UI, or [http://localhost:8000/docs](http://localhost:8000/docs) for the interactive API docs.

### Your own application: `app.py`

Put your tools and resources in your own files, then list them in an `app.py`
next to them. Everything else has a default.

```python
# app.py
from SIMPLE_STEPS import App, Loaded, env
import my_tools                                # your @simple_step_tool functions
from my_resources import ClinicalDB            # your @simple_step_resource classes

app = App(
    tools=[my_tools],
    resources=[ClinicalDB],
    loaded={"study": Loaded(ClinicalDB, url="postgres://study",
                            api_key=env("DB_KEY"), locked=["url"])},
)

if __name__ == "__main__":
    app.serve()
```

Start it with `python app.py`, or run `simple-steps` in that folder: the server
finds `app.py` and serves the `App` it defines. Tools come only from the
`App`'s `tools=[…]` and the standard set: nothing else in the folder is
imported. Without an `app.py`, the standard tools are offered.

| `App(…)` setting | default |
|---|---|
| `tools` | none: the standard tools only |
| `resources`, `loaded` | none |
| `workspace` | the folder `app.py` is in |
| `title`, `host`, `port` | `"Simple Steps"`, `127.0.0.1`, `8000` (the next free port if taken) |
| `cell_types` | the built-in cell types (images, Plotly, tables, JSON) |
| `freeze` | `False`; `True` refuses new tools once the server is up |
| `agent` | a local Ollama model if one is running (`llama3.2:3b`); `Agent(model="qwen2.5:7b")` to choose; `False` for none |
| `step_palette` | `"vaporwave"`: the palette that colours the steps when the app starts. Built-ins: `vaporwave`, `muted`, `ocean`, `sunset`, `forest`, `slate`, `classic`. Users can switch it in **Settings** |
| `step_palettes` | none: your own palettes, by name — a list of colours used in turn, or `{"gradient": [first, …, last]}` blended along the workflow |

**Step colours.** An app sets its look with its defaults:

```python
app = App(
    tools=[my_tools],
    step_palettes={
        "brand": ["#1d3557", "#457b9d", "#2a9d8f"],      # used in turn
        "dusk": {"gradient": ["#1d3557", "#e76f51"]},    # first step to last
    },
    step_palette="dusk",                                 # what the app starts with
)
```

Colours are `#rrggbb`; header text is white, so mid-to-dark colours read best.
A bad colour or an unknown palette name stops the `App` with the reason. Your
palettes appear in **Settings → Step colours** beside the built-ins; a user's
choice there lasts until the server restarts, then the app's default applies
again. A colour set on a single step (its own settings) always wins.

### The agent

The chat panel's agent **proposes** steps; you choose which to keep, apply
them, and run them. It never runs anything itself, and every formula it
proposes is checked (it compiles, reads only earlier steps, uses only your
tools and resources) before you see it. By default it uses a local
[Ollama](https://ollama.com) model:

```bash
ollama pull llama3.2:3b      # small; a 7–8B model (qwen2.5:7b) gives better proposals
```

Any OpenAI-compatible server works too, or Anthropic's API, or your own
function:

```python
App(agent=Agent(model="qwen2.5:7b"))                                      # Ollama
App(agent=Agent(model="…", base_url="https://…/v1", api_key_env="OPENAI_API_KEY"))
App(agent=Agent(model="…", api="anthropic", api_key_env="ANTHROPIC_API_KEY"))
App(agent=Agent(generate=lambda messages: "…"))                           # any model
```

Without a model the app works as usual and the panel says why the agent is off.

### Desktop mode (no browser)

Run Simple Steps as a **native desktop window** — same exact UI, no browser required. A native OS window opens using [pywebview](https://pywebview.flowrl.com/), and the working directory you launch from becomes the workspace root.

#### Install

```bash
# If you haven't already:
pip install -e ".[desktop]"
# or just add pywebview to an existing install:
pip install pywebview
```

#### Launch

```bash
# Dedicated command:
simple-steps-local

# Or as a flag on the main CLI:
simple-steps --local
```

That's it — a native window opens with the full Simple Steps UI. The directory you `cd` into before running the command is the workspace shown in the app.

```
  ┌─────────────────────────────────────────────┐
  │       ⚡ Simple Steps v0.1.3 (Desktop) ⚡     │
  ├─────────────────────────────────────────────┤
  │  Mode:        Native window (pywebview)      │
  │  Backend API: http://127.0.0.1:8000/api      │
  │  Workspace:   /Users/you/my-data-project     │
  │    📋 2 project(s), 5 pipeline(s)            │
  └─────────────────────────────────────────────┘
```

#### Desktop-specific flags

| Flag | Description | Default |
|---|---|---|
| `--width PX` | Window width in pixels | `1280` |
| `--height PX` | Window height in pixels | `860` |
| `--title TEXT` | Custom window title | `Simple Steps — <workspace>` |
| `--debug` | Enable right-click → Inspect (web dev tools inside the window) | off |

All other flags (`--port`, `--host`, `--workspace`, `--projects-dir`) work identically to the browser version.

#### How it works

1. The FastAPI backend starts in a background thread on `127.0.0.1:<port>`
2. If the preferred port (default 8000) is busy, a free port is auto-selected
3. Once the backend is ready, a native window opens pointing at the local server
4. When you close the window, the entire process exits cleanly

#### Desktop examples

```bash
# Open from a specific project directory
cd ~/my-analysis-repo
simple-steps-local

# Custom window size
simple-steps-local --width 1600 --height 1000

# Use a workspace other than cwd
simple-steps-local --workspace ~/shared-team-repo

# With a custom title
simple-steps-local --title "Team Pipeline Tool"

# Enable dev tools (right-click → Inspect in the window)
simple-steps-local --debug

# Via the main CLI shortcut
simple-steps --local --port 9000
```

> **Tip:** Desktop mode is great for demos, workshops, or shipping Simple Steps to non-technical users who don't want to open a browser. The UI is pixel-for-pixel identical.

### CLI options

| Flag | Description | Default |
|---|---|---|
| `--port PORT` | Server port | `8000` |
| `--host HOST` | Bind address (`0.0.0.0` for all interfaces) | `127.0.0.1` |
| `--dev` | Enable auto-reload on Python file changes | off |
| `--no-browser` | Don't auto-open the browser on start | off |
| `--local` | Launch as a native desktop window instead of a browser (requires `pip install simple-steps[desktop]`) | off |
| `--workspace DIR` | Workspace root (its `projects/` holds the workflows; its `app.py` is served) | current directory |
| `--projects-dir DIR` | Directory for saved workflows | `<workspace>/projects` |

### Examples

```bash
# Custom port, don't open browser
simple-steps --port 9000 --no-browser

# Launch as a native desktop window
simple-steps --local

# Dev mode with auto-reload
simple-steps --dev

# Bind to all interfaces (e.g. for Docker or remote access)
simple-steps --host 0.0.0.0 --port 8080

# Store projects in a custom directory
simple-steps --projects-dir ~/my_pipelines

# Run from a specific workspace root
simple-steps --workspace ~/my-analysis-repo

# Desktop window from a specific directory with custom size
simple-steps-local --workspace ~/my-analysis-repo --width 1600 --height 1000
```

### Environment variables

| Variable | Description |
|---|---|
| `SIMPLE_STEPS_WORKSPACE` | Workspace root directory (alternative to `--workspace`) |
| `SIMPLE_STEPS_PROJECTS_DIR` | Override the project storage directory (alternative to `--projects-dir`) |

---

## Development Setup

If you want to work on the frontend or run the backend and frontend separately:

### Backend (dev mode)

```bash
pip install -e ".[dev]"
simple-steps --dev --no-browser --port 8000
```

Or manually with uvicorn:

```bash
python -m uvicorn SIMPLE_STEPS.main:app --reload --port 8000 --app-dir src
```

### Frontend (dev mode)

```bash
cd frontend
npm install
npm run dev        # Vite dev server on http://localhost:5173
```

The Vite dev server proxies API requests to `http://localhost:8000/api`. Both servers must be running during frontend development.

### Rebuild the bundled frontend

After making frontend changes, rebuild the production bundle that ships with the pip package:

```bash
python -m SIMPLE_STEPS.build_frontend
```

This runs `npm run build`, patches the API URL for same-origin serving, and copies the output into `src/SIMPLE_STEPS/frontend_dist/`.

---

## How Tools Work

A **tool** is a plain Python function, decorated and listed in your `App`:

```python
# my_tools.py
from SIMPLE_STEPS import simple_step_tool

@simple_step_tool(name="Extract Video Metadata", category="YouTube")
def extract_metadata(url: str) -> dict:
    """Fetch title, views, and author for a video URL."""
    return {"title": "...", "views": 9000, "author": "..."}
```

```python
# app.py
from SIMPLE_STEPS import App
import my_tools

App(tools=[my_tools]).serve()
```

It then appears in the formula bar's autocomplete and the Environment panel,
with its parameters read from its signature and `Args:` docstring.

### Use it in the formula bar

A step is written in core's syntax: the tool, its modifiers in brackets (the
outermost is the *shape verb*), and the step it reads.

```
=fetch_videos[mod.source()](channel_url="https://youtube.com/@mkbhd")
=extract_metadata[mod.map()](wf["videos"])
=extract_metadata(wf["videos"])              # the verb inferred from the tool
=identity[mod.select(columns=["title"])](wf["meta"])
=join(wf["meta"], wf["stats"], on="url")
```

| Verb | What the step does |
|---|---|
| `source` | runs the tool once, with no input |
| `map` | one call per row of the input |
| `filter` | keeps the rows where the tool returns `True` |
| `expand` | one row per item of the list the tool returns |
| `collapse`, `group` | many rows into one, overall or per group |
| `table` | the tool gets the whole input table |
| `select`, `drop`, `rename`, `sort`, `slice`, `distinct`, `widen` | reshape without a tool (`identity`) |

`=[1, 2, 3]`, `={"x": 1}` and `=7` are steps too: values.

---

## Workflow Files

Workflows are saved as plain JSON in the workspace, as
`projects/<project>/<name>.simple-steps-workflow`:

```json
{
  "format_version": 2,
  "name": "YouTube Analysis",
  "steps": [
    {"name": "videos", "expression": "fetch_videos[mod.source()](channel_url=\"https://youtube.com/@mkbhd\")"},
    {"name": "meta", "expression": "extract_metadata[mod.map()](wf[\"videos\"])"}
  ]
}
```

Each step is a name and its expression; steps may also carry `meta` (label,
colour, notes).

---

## Project Structure

```
Simple_Steps/
├── src/
│   └── SIMPLE_STEPS/              # The pip-installable package
│       ├── cli.py                 # `simple-steps` entry point: run, --load-examples
│       ├── examples/              # Shipped examples: thin apps over core's examples;
│       │                          #   `simple-steps --load-examples` copies them
│       ├── example_apps.py        # Builds them from core's, and checks them through the UI's routes
│       ├── example_check.py       # The 1.x checker (agent_demo, scripts/ui_status)
│       ├── cli_dev.py             # `simple-steps-dev` — backend + Vite together
│       ├── cli_local.py           # `simple-steps-local` desktop mode (pywebview)
│       ├── build_frontend.py      # Bundle builder (python -m SIMPLE_STEPS.build_frontend)
│       ├── main.py                # FastAPI app, REST endpoints, SPA serving
│       ├── core_bridge.py         # The seam to simple-steps-core (contracts, resources)
│       ├── application.py         # App: the tools, resources and settings of an app
│       ├── decorators.py          # @simple_step_tool, simple_step_resource
│       ├── operation_formula.py   # Thin UI side of formulas; core reads them
│       ├── kernels.py             # Each open workflow, live, as a core workflow
│       ├── engine.py              # Runs a step; stores its output for /api/data
│       ├── operations.py          # The standard tools (sources, JSON, cleaning)
│       ├── models.py              # Pydantic models
│       ├── file_manager.py        # Workflow JSON persistence
│       ├── agent/                 # the copilot: checked proposals, any LLM (plan 128)
│       └── frontend_dist/         # Bundled production frontend (generated)
├── frontend/                      # React + TypeScript app (source)
│   └── src/
│       ├── components/            # UnifiedToolbar, OperationColumn, Sidebar …
│       ├── hooks/                 # useWorkflow (central state)
│       ├── services/              # api.ts (REST client)
│       └── utils/                 # formulaParser.ts
├── external/
│   └── simple-steps-core/         # Submodule. The backend's heart; read-only here
├── tests/                         # pytest tests
│   └── fixtures/                  # Workflow fixtures + the PipelineRunner harness
├── docs/                          # Map in docs/README.md; user + developer guides in docs/usage_docs (served in the UI)
├── scripts/                       # Guardrails, coverage, install smoke test
└── pyproject.toml                 # Package config, dependencies, CLI entry points
```

---

## Testing

```bash
# Backend tests
pytest -q

# Frontend type-check
cd frontend && npx tsc --noEmit

# Frontend test suite
cd frontend && npm test
```

---

## Coverage (backend + frontend)

To run coverage for both backend (pytest) and frontend (vitest), there's a small helper script:

```bash
./scripts/run_coverage.sh
```

Notes:
- The frontend coverage run requires Node.js and npm. The script will run `npm install` in `frontend/` if needed.
- Backend coverage uses `pytest --cov=src` and prints a terminal summary.


## Documentation

Start at [`docs/README.md`](docs/README.md), the map of every doc. The main ones:

| Doc | Description |
|---|---|
| [`docs/usage_docs/user/`](docs/usage_docs/user/) | Using the app (also in the app's Docs panel) |
| [`docs/usage_docs/developer/`](docs/usage_docs/developer/) | Building an app from your Python functions |
| [`usage_docs/developers/desktop-mode.md`](usage_docs/developers/desktop-mode.md) | Running Simple Steps as a native desktop app (no browser) |
| [`docs/system_design/`](docs/system_design/) | How it works inside, on `simple-steps-core` |
| [`docs/dev_plan/`](docs/dev_plan/) | What is being changed next |
| [`docs/core-proposals/`](docs/core-proposals/) | Changes requested of `simple-steps-core` |
| [`docs/cleanup-map.md`](docs/cleanup-map.md) | What was removed, what is staged for removal |

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `simple-steps: command not found` | Make sure your virtualenv is activated: `source .venv/bin/activate` |
| `simple-steps-local: command not found` | Install the desktop extra: `pip install -e ".[desktop]"` or `pip install pywebview` |
| `❌ pywebview is not installed` | Run `pip install simple-steps[desktop]` or `pip install pywebview` |
| Desktop window is blank or won't open | On macOS, pywebview uses WebKit (built-in). On Linux, install `python3-gi gir1.2-webkit2-4.0`. On Windows, it works out of the box. |
| Desktop window: right-click doesn't show Inspect | Launch with `--debug` flag: `simple-steps-local --debug` |
| Frontend shows "no frontend build found" JSON | Run `python -m SIMPLE_STEPS.build_frontend` to compile the React app into the package |
| Port already in use | Use `--port` to pick a different port, or `kill $(lsof -t -i:8000)`. Desktop mode auto-picks a free port. |
| Tools not appearing in the UI | List their module in `app.py`'s `App(tools=[…])`, and decorate each with `@simple_step_tool` |

---
## Architecture

```
┌─────────────────────────────────┐     HTTP/REST      ┌──────────────────────────────┐
│  React Frontend  (Vite + TS)    │ ◄────────────────► │  FastAPI Backend  (Python)   │
│                                 │                     │                              │
│  • Step canvas (arrow headers)  │                     │  • App: your tools/resources │
│  • Formula bar + Formula panel  │                     │  • simple-steps-core: reads  │
│  • Data grid (Glide)            │                     │    formulas, runs workflows  │
│  • Resource column, copilot     │                     │  • Workflow file manager     │
└─────────────────────────────────┘                     └──────────────────────────────┘
```

**Frontend:** React 18, TypeScript, Vite, Glide Data Grid, Monaco (formula bar), Material Symbols icons  
**Backend:** FastAPI, Pydantic v2, pandas, uvicorn, [`simple-steps-core`](https://github.com/stusynakowski/simple-steps-core)  
**Python:** 3.10+ (developed and tested on 3.13)

---


## License

MIT
