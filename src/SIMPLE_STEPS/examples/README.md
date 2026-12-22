# The Simple Steps examples

Small examples, each a complete Simple Steps application, and a main example
with every workflow in one place. Every workflow is **core's**
(`simple_steps_core.examples`), written in core 2.0's syntax, with what each
step should give. The app imports them; nothing here is a copy. `runme.py`
proves the UI gives core's results.

```
examples/
├── app.py            the main example: every workflow in one project
├── runme.py          checks every workflow through the routes the UI calls
│
├── basic/            core verbs and data manipulation       → basic/README.md
├── dummy_llm/        resources: dummy databases and models  → dummy_llm/README.md
├── resource_kinds/   one resource of every kind              → resource_kinds/README.md
├── plotly_charts/    Plotly charts and other rich cells      → plotly_charts/README.md
├── image_processing/ a folder of images as a resource        → image_processing/README.md
├── bad_examples/     mistakes, and how to fix them           → bad_examples/README.md
└── agent_demo/       build a workflow by asking the agent    → agent_demo/README.md
```

A sub-example is an `app.py` and a README. The `app.py` is one call:

```python
from SIMPLE_STEPS.example_apps import core_app

app = core_app(["table-tools", "all-orchestrations"], project="basic",
               title="Basic: core verbs and data manipulation")
```

It offers those workflows' tools, resource types and ready-made resources,
and writes the workflows to `~/.simple-steps/examples/<project>/` when it
starts. Their source, with each tool's docstring, is in simple-steps-core,
`simple_steps_core/examples/`.

`agent_demo/` is the exception for now: the agent works on 1.x, so its tools
and workflows are its own until the agent moves onto core 2.0.

## Install and run

```bash
python3 -m venv .venv && source .venv/bin/activate
python -m pip install simple-steps          # or: pip install /path/to/Simple_Steps
simple-steps --load-examples                # copies these examples to ./examples
```

Then:

```bash
simple-steps run examples/app.py              # every workflow; open one and press Run Workflow
simple-steps run examples/basic/app.py        # one sub-example on its own
python examples/runme.py                      # check every workflow
```

## What `runme.py` checks

Each workflow of the main example is listed and loaded from its project,
opened, every step run and read back the way the UI does it
(`/api/workflow/open`, `/api/run`, `/api/view`), and compared with what core
says each step should give:

```
ok   table-tools
ok   mistakes
...
22/22 give what core says, through the UI's routes
```

A rich cell (an image, a table, a figure) is compared by its type, as the
grid shows it: its summary, not its pixels. `mistakes` is checked against
core's list of cases: each refused step stays in the workflow, invalid,
saying why; each failing one fails its rows. `local-llm` runs only where
Ollama has the model, and is skipped with the reason otherwise.

Three workflows aren't in core's examples yet: `mistakes`, `local-llm` and
`all-examples` (one workflow over several examples' tools). They're made
from core's parts in `SIMPLE_STEPS/example_apps.py` until core holds them.

## The formula syntax

The workflows are written in core 2.0's syntax; core's `docs/reference.md`
and `tutorial/` are the guide.
