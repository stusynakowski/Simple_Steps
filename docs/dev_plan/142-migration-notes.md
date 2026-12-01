# 142 notes — what to throw out, and the workflow tests that prove the UI matches core

> **Notes, not a plan**, started 2026-11-30. Nothing here has been removed or
> changed. Each removal is confirmed with the owner first, with what it costs
> (`docs/context.md`, CLEANUP). Companion to [142-core-2.0.md](142-core-2.0.md).

## 0. The aim

**Every workflow test proves the UI gives exactly what core gives.** Core's
acceptance tests are the oracle: core's D13 makes the app's examples core's
acceptance tests (`tests/acceptance/<example>/` in core: the tools, the saved
workflow in the new syntax, its Python twin, run three ways that must agree).
The app's job is then one more way in: the same workflow sent as the UI sends
it (open, edit, run) must give the same text, states, problems, schema and
table (142 §6.1, "equal").

So the clean migration is:

1. Move every workflow the app tests into core's acceptance shape (core owns
   the expected answers).
2. Replace the app's own checking of those workflows with one replay: core's
   workflow, through the UI's path, compared with core's result.
3. Then throw out whatever only existed to check or run the old path.

## 1. The workflows to migrate

Baseline on 2026-11-30: backend 297 passed, frontend 144 passed.

| Workflow | Steps | In core's acceptance tests? |
|---|---|---|
| `basic/all-orchestrations` | 45 | **yes** (`tests/acceptance/basic/`, 44 steps, each compared with the old engine) |
| `basic/table-tools` | 19 | **yes** |
| `bad_examples/mistakes` | 23 | no: core asks for it (142-review, "Core asks of the app" 1) |
| `bad_examples/corrected` | 24 | no: as above |
| `image_processing/images` | 13 | no: needs cell types (M11) |
| `dummy_llm/resources`, `local-llm` | 11, 3 | no: needs resource specs (M4) |
| `resource_kinds/resource-kinds` | 11 | no: needs M4 |
| `plotly_charts/rich-cells`, `table-filter-chart` | 5, 3 | no: needs M11 |
| `agent_demo/reference`, `start` | 7, 1 | no: the agent's; check it imports without the app |
| `main/all-examples` | 10 | no: spans every sub-example's tools |
| `tests/fixtures/table_workflows/*` (6) | 1–2 each | no: candidates to fold into `basic` as steps, or into core's corpus |
| `tests/fixtures/selection_workflows/*` (4) | 2 each | no: as above; `select-cell` once held the `KeyError: 0` bug, keep it as a case |

**To do for core** (from its 142-review): each example's tools must import
without the app beyond the decorator (check `dummy_llm`, `resource_kinds`,
`plotly_charts`, `image_processing`, `bad_examples`), and each workflow's
expected outputs as its `runme.py` checks them.

## 2. The harness: what exists, and what it becomes

**What exists:** `src/SIMPLE_STEPS/example_check.py` already does the shape
we want, on 1.x: it runs a saved workflow the way the UI's Run does (through
`engine.run_operation`, the whole workflow sent each time) and its Python twin
directly in core, and compares every step. Each example's `runme.py` uses it;
`tests/test_examples.py` runs those (5 tests, one per example).

**What it becomes:**

- **Now (1.x)**: `example_check` switches from the whole-workflow path to the
  A1 path (`/api/workflow/open` + `edit` + `run` with only the key). Same
  comparisons, the path the UI really uses.
- **A2**: the same over the socket, with versions.
- **A4**: the left side becomes **core's acceptance workflow and its result**
  (imported from core, not kept in the app), the right side the UI's path.
  The app keeps no expected values of its own. One parametrized test per
  core acceptance workflow; adding one in core adds it here.
- **T3** (142 §6.2): recorded edit logs replayed as S, P, U, R; the first logs
  come from real sessions once A1 makes edits calls.

Compare as 142 §6.1: values with `assert_frame_equal`, cell states and lineage
exactly; timing, per-process ids and who made the edit excluded and listed.

## 3. The tests, file by file

| Test file | Tests | What it checks | Fate |
|---|---|---|---|
| `test_formula_switching.py` (+ `fixtures/switch_sweep.py`) | **183** (62% of the backend) | each tool × verb in the editor writes a formula that runs or is refused when written; uses `operation_formula`, `core_bridge.bound`, and `/api/workflow/sync` once (line 189) | the main guard on the formula bar until A4. At A4 its subject goes (core's `read`/`check` replace it): retire, and carry any case core lacks into core's corpus. Line 189 moves to open/edit first |
| `test_table_manipulations.py` (+ `fixtures/run_pipeline.py`, `mock_table_ops.py`) | 29 | the six `table_workflows` run, via the whole-workflow `/api/run` | migrate the workflows (§1); then the test becomes the replay (§2). Uses deprecated `@simple_step`; docstring names the removed `mock_table_manipulations` project; no REQ ids beyond REQ-CORE-001 |
| `test_tabular_selection.py` | 4 | the four `selection_workflows` | as above; **no REQ/TEST ids** |
| `test_examples.py` | 5 | every example's `runme.py` | becomes the replay over core's acceptance workflows (§2); the one place the UI-equals-core claim lives |
| `test_workflow_server.py` | 14 | A1: the server owns the workflow (REQ-WF-001…007) | stays to A4; at A4 most of it is core's versioned edits (M8), what stays is the kernel manager |
| `test_session_isolation.py` | 5 | cookie sessions keep kernels apart | stays (the app's); uses deprecated `@simple_step`; its `/api/data`, `/api/progress` calls move to the socket at A2 |
| `test_run_feedback.py` | 5 | `/api/run` reports core's warnings | at A2/A4 becomes events; the claim stays |
| `test_tool_handle.py` | 6 | a decorated tool is core's tool handle | at A4 core's own (D4: the decorators are core's); retire with `decorators.py` |
| `test_environment.py` | 8 | what the Environment explorer is told | at A4 reads `Catalog.describe()`; the claim stays |
| `test_agent_model.py` | 20 | the copilot's model setting | the app's; stays |
| `test_file_api.py` | 9 | file API stays inside the workspace | the app's; stays |
| `test_workspace_state.py` | 9 | the cross-launch state file | the app's; stays; **no REQ/TEST ids** |

Frontend (27 files, 144 tests): `formulaParts.test.ts` and `expression.test.ts`
test code that goes at A4 (core's language layer replaces it); `api.test.ts`
and the `useWorkflow*` tests change shape at A3 (`connection/`, `kernel/`).
The rest test components and stay.

## 4. What to throw out

### 4.1 Dead since A1 (could go now, after their callers move)

| What | Callers still using it |
|---|---|
| `POST /api/workflow/sync`, `kernels.sync_only`, `WorkflowSyncRequest` (`models.py:243`) | `test_formula_switching.py:189`, `scripts/probes/probe_*` |
| `/api/run`'s `workflow_steps`, `resources`, `workflow_groups` (`models.py:233`, `main.py:581`, `engine.run_operation`'s branch at `engine.py:151–184`) | `example_check.py:113`, `examples/agent_demo/copilot.py:118`, `scripts/ui_status/status.py:82`, `scripts/smoke_install.py:264`, `tests/fixtures/run_pipeline.py:173` |
| `syncWorkflow` in `frontend/src/services/api.ts:191`, `workflowSteps` in the run call (`api.ts:424`) | none in the UI |
| `scripts/probes/probe_async_freeze.py`, `probe_run_nonblocking.py` | one-off; in git history |

Order: move the five callers to open + edit + run (`smoke_install.py` and
`example_check.py` matter most: they are the gates), check their tests pass
unchanged, then delete.

### 4.2 The deprecated alias (anytime)

`@simple_step` (`decorators.py:47`, re-exported in `__init__.py:24`); used by
`tests/test_session_isolation.py:22` and `tests/fixtures/mock_table_ops.py`.
Switching them to `@simple_step_tool` changes no test's assertion.

### 4.3 At A4 (replaced by core)

`operation_formula.py`, `core_bridge.py`, `grid_runner.py`, `engine.py`,
`progress.py`, `models.py`, `environment.py`, most of `resources.py`,
`catalog.py`, **all of `decorators.py`** (core keeps the names, D4), most of
`kernels.py`, `cell_types.py`'s registry, the formula/sync/run/view/progress
endpoints in `main.py`; frontend `formulaParser.ts`, `formulaParts.ts`,
`expression.ts`, `types/models.ts`, most of `services/api.ts`; seven of
`operations.py`'s tools. About 4,500 lines.

Until then: **don't add to them.**

### 4.4 Tests and fixtures that go with what they test

- `test_formula_switching.py` and `fixtures/switch_sweep.py` at A4, after any
  case core lacks is in core's corpus.
- `fixtures/run_pipeline.py`, `mock_table_ops.py`, `table_workflows/`,
  `selection_workflows/` once their workflows live in core (§1).
- `test_tool_handle.py` at A4.
- `example_check.py`'s own expected values, once core's acceptance tests hold
  them.

### 4.5 Docs

| Doc | Becomes |
|---|---|
| `core_migration.md`, `140-core-1.0.3.md` | archived at A4: 1.x migrations |
| `136-consolidation-plan.md` | its app↔core overlap and corpus are 142 §6–§7; the rest (grid model, editing, lineage) stays, re-pointed at 2.0 |
| `141-step-groups.md` | the UI half stays; the core half is core's sections |
| `../core-proposals/008`, `010`–`015` | closed or carried into 016 at A4; 016 is the live list |
| `docs/context.md` | the core-update steps become `bump_core.py`; "the pin and the submodule must match" stays, kept by the script |
| `scripts/core_asks.py`, `scripts/core_probes/` | the probe ported to 2.0 (T8); 1.x probes archived |

(142's D5 entry was corrected 2026-12-01: the decorators are core's, users'
code unchanged; the app's wrappers go.)

### 4.6 Anytime (no dependency on 2.0)

Ask the owner per item: the `@simple_step` alias (§4.2); `guardrails.py`
against `docs/context.md` (142 D9); `requires-python` saying `>=3.10` while
only 3.13 is tested; the `SIMPLE_STEPS` → `simple_steps` rename (142 D7).

## 5. Open, for the owner

1. **The table and selection fixtures**: fold them into `basic` as steps, or
   send them to core as corpus cases?
2. **The 183 switching tests**: is "retire at A4, carrying uncovered cases to
   core" the right fate, or should a slimmer UI-side version stay (the editor
   writes what core reads)?
3. **Phase**: moving tests needs CLEANUP, not IMPL (`docs/context.md`); and
   `scripts/guardrails.py` still lets IMPL edit `tests/**`. Which to fix?
4. **When to start**: §4.1 can go before A2 (fewer paths to carry into the
   socket), or wait and go with A4 in one pass.
