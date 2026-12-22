# Specification: The shipped examples

The examples in `src/SIMPLE_STEPS/examples/` ship in the wheel
(`simple-steps --load-examples`) and are the first thing a new user runs.
They prove, by running, that the app gives what core gives: the same
workflow, run through the UI, has the same result as in core.

Since 2026-12-22 (dev_plan/142, owner) each workflow exists once, in core
(`simple_steps_core.examples`), in core 2.0's syntax, with what every step
should give. The app imports them; it copies no tool, resource or workflow.
`agent_demo/` is the exception until the agent moves onto 2.0: its tools and
workflows are its own (1.x), and its checks are in its `runme.py`.

## 1. Structure

- **REQ-EX-001:** the examples are a main example and sub-examples, one per
  theme: `basic/`, `dummy_llm/`, `resource_kinds/`, `plotly_charts/`,
  `image_processing/`, `bad_examples/` (and `agent_demo/`). A sub-example is
  an `app.py` and a README: the `app.py` is one call,
  `SIMPLE_STEPS.example_apps.core_app(names, project=, title=)`, offering
  core's examples *names* (their tools, resource types and ready-made
  resources) and writing their workflows, in core 2.0's saved form
  (`"core": "2.0"`), to `~/.simple-steps/examples/<project>/projects/<project>/`.
- **REQ-EX-002:** the main example's `app.py` offers every example workflow
  in one project, among them `all-examples`, one workflow over several
  examples' tools and resources.
- **REQ-EX-006:** `bad_examples/` shows mistakes and their corrections, from
  core's one list of cases (`simple_steps_core.examples.mistakes.cases`): its
  `mistakes` workflow is each case written wrong, after the good steps they
  read; `corrected` is core's example. Each mistake goes wrong the way its
  case says (refused: kept `invalid`, saying why; fails: its rows fail); each
  correction runs.
- Workflows core doesn't hold yet (`mistakes`, `local-llm`, `all-examples`)
  are made in `example_apps.EXTRAS` from core's parts, in core 2.0's syntax,
  until core holds them (core-proposals/016 A6).

## 2. Checking

- **REQ-EX-003:** `examples/runme.py` checks every workflow of the main
  example through the routes the UI calls: listed and loaded from its
  project, opened (`/api/workflow/open`), every step run (`/api/run`), each
  read back (`/api/view`), and compared with core's record
  (`examples.compare`; a rich cell by its type, as the grid shows it). A
  workflow made from core's parts is checked against its cases (mistakes) or
  for every step completing. A known difference is listed exactly, with why,
  in `example_apps.KNOWN`. A workflow that needs something absent (a local
  model) is skipped with the reason. It exits non-zero on any difference.
- **REQ-EX-004:** that check covers the main workflow, `all-examples`.
- **REQ-EX-005:** the check runs in the test suite (`tests/test_examples.py`),
  and the full install test runs `runme.py` from the copy `--load-examples`
  makes.
