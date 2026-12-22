# 144 — The step editor on core 2.0: what core gives, then the UI built on it

**Status:** proposed (2026-12-22). The owner: "move the step editor onto
2.0's model. I want to review the current core capabilities so that we build
the UI off of it." §1 is that review. Every line was **run** at the pin,
core `v2.0.0a1` (`14682a0`), through the app's one door, `k.handle` (the
probes are listed in §6). §2 is what the app does today, §3 the plan, §4 the
decisions.

**Re-run at the app's actual pin, `v2.0.0a2` (`4a2a688`), 2026-12-22.** The
rows below hold, with these differences:
- Messages name steps by **id** (`s1`, `s2`), not by name. `GetCell` with a
  step's name is refused (`H1` "no step with id 'p'").
- `CellOf` now has `cell_type` and `summary`, but still **no `call`**: a cell
  gives `sources` (`["p[1].j"]`) only.
- `Undo` after `SetExpression` **still removes the whole step** instead of
  putting the old expression back.
- `lang.from_text(text, tools)` reads the **longhand** only. The shorthand
  (`mod.map()`) is refused there ("inside the brackets go modifiers,
  mod.<class>.<word>(…)"). So the structure comes from `Check`'s canonical
  text read by `from_text`, which gives `Expression(tool, modifiers
  [Modifier(cls, word, args)], bindings [(param, Pick | Literal | …)])`.
  `wf["p"][1]["j"]` reads back as a one-cell pick.

Why now: the Modify gestures (143 §3.5) all write the step's expression
through the step editor's parts, and today those parts are 1.x's. On a 2.0
workflow the app's parser refuses valid per-row formulas (143 §3.5.3).

---

## 1. What core 2.0 gives a step editor (run 2026-12-22)

### 1.1 What a step is written as

    tool[modifiers](parameter=binding, …)

| Rule | Run | Refusal |
|---|---|---|
| **Brackets are required.** `to_f(temp=…)` alone calls the function | refused | `RT1` "a step has brackets: to_f[mod.map()](…)" |
| **A bare pick isn't a step.** `wf["p"][0:1]` | refused | `RT1` "a step is a call: …". A pick as a step is a table verb (`core.take`) |
| **Each argument is bound by name.** `cell=wf["p"]["j"]` | staged | |
| A whole step fills parameters by **column name**: `extract_json[mod.map()](wf["p"])` | refused when no column is named `cell` | `R5` "'cell' isn't a column of 'p' … a column isn't chosen by its type" |
| Positional fill, more generally | **wrong at the pin** (core's `model_check.py`: ✗ "positions fill in order …") | |
| An unknown parameter | refused | `RF3` "extract_json has no parameter 'cel'" |
| A required parameter left unbound | refused | `R7` "… has no default, and nothing is bound to it" |
| A column that isn't there | refused | `C2` "'p' has no column 'tmp'", with the fix "its columns: name, temp, ward" |
| A filter whose tool doesn't answer yes/no | refused | `R19` "keep_if needs a tool that says yes or no; extract_json returns str" |

**What an argument can be given** (all staged):

| Binding | Means |
|---|---|
| `wf["p"]["temp"]` | each row's own value (per-row calls) |
| `wf["p"][0]["temp"]` | one value, the same for every call |
| `wf["p"][cols["temp"] > 37]["temp"]` | the rows that match |
| `wf["lim"]` | another step's value (a control) |
| `37`, `"a"`, `[…]`, `{…}` | a literal |
| `res["name"]` | a resource |

### 1.2 Modifiers: shorthand written, longhand kept

Core keeps **two texts** for a step: `written` (what was typed) and `text`
(the canonical longhand). The longhand has **four classes, always in this
order**: input → calls → run → output (`components.CLASSES`, `WORDS`;
`Describe` returns them as `words`).

| Class | Words (settings) |
|---|---|
| **input**: how arguments arrive | `nest` (param, over, form) · `convert` (param, to) · `as_keywords` · `as_positions` · `lookup` (param, on) |
| **calls**: how often the tool runs | `once` · `each_row` · `each_group` (by) · `each_combination` (of) · `each_column` · `fold` (initial, by) |
| **run**: how a call is run | `time_limit` · `progress` · `on_failure` (retry, default, stop_after, catch, per) · `cancel` · `pace` |
| **output**: what becomes rows | `place` (where) · `keep_if` · `unnest` (into) · `keep_input` · `rename` (to) · `expect` (rows, columns) |

The **shorthands** people write (`Describe.words.shorthands`), and what core
stores for them:

| Written | Canonical (run) |
|---|---|
| `mod.map()` | `mod.calls.each_row(), mod.output.place("row")` |
| `mod.filter()` | `mod.calls.each_row(), mod.output.keep_if()` |
| `mod.try_except(default=None)` | `mod.run.on_failure(default=None, per="call")` |
| `mod.sort(by="temp")(wf["p"])` | `core.take[mod.calls.once()](table=wf["p"], sort=["temp"])` |

The full list of shorthands: how a tool is called (`map`, `filter`,
`expand`, `collapse`, `assign`, `fold`, `sweep`, `pipe`, `source`,
`transform`, `rolling`, `expanding`, `auto`), wrappers (`retry`, `timeout`,
`try_except`, `breaker`, `expect`, `cast`, `name`), and table verbs with no
tool (`select`, `drop`, `slice`, `sort`, `distinct`, `rename`, `widen`,
`pack`). Core's own tools: `take`, `nest`, `unnest`, `combine`, `append`,
`align`, `join`, `cross`, `lookup`, `convert`, `rename`, `pivot`, `unpivot`,
`fill`, `identity`, `gather`, `total`, `mean`, `min`, `max`, `count`, `rank`,
`shift`, `load_table`.

### 1.3 What the messages say

| Message | Gives | For the editor |
|---|---|---|
| `Snapshot` | each step: `written`, `text` (canonical), `reads`, `status` {`word`, `why`, `problems` [{`condition`, `message`, `fix`}], `warnings`} | what's there; both texts |
| **`Check(text)`** | the canonical text and the status it *would* have; **nothing recorded** | live checking as you edit: every refusal above, with its code and fix |
| `Describe` | tools: `name`, `summary`, `doc`, `parameters` [{`name`, `type`, `required`, `default`, `doc`}], `returns`; `words` (classes and shorthands); resource types; ready-made resources | the tool picker, the argument fields, the modifier picker |
| `GetSheet` | `columns`, `types`, rows | which columns a binding can read, and their types |
| `GetCell` | `value`, `state`, `why`, `sources` (`["p[1].temp"]`) | the call behind a cell (with the step's arguments) |
| `Undo` / `Redo` | `Done` | **to check:** an `Undo` after `SetExpression` removed the whole step instead of putting the old expression back |

### 1.4 In core's Python API but not in `k.handle`

| Python API (core's `reference_probe.py`: 54 ✓ of 54) | Through `k.handle` |
|---|---|
| `f.expression.tool`, `.modifiers`, `.arguments` (`{'temp': Pick(step='p', columns='temp')}`), `.reads` | texts only. The structure is read with core's own reader, `lang.from_text` (built to run in a browser too, 142 A5) |
| `f.data.cell(1, "f").call` → `to_f(p[1].temp=30.0)` | `sources` only |
| `f.data.came_from`, `f.data.used_by` | not asked yet |
| `f.undo()`: one step's latest change | the workflow's `Undo` (see 1.3) |

### 1.5 Not built at the pin

From core's `capabilities.py` (16 ✓, 3 ✗) and its planned list:
`.to_dict()` / `.to_frame()` / `.each()` (how a pick arrives), re-running
failed cells, a cell's short summary, cancel and progress, `mod.label`,
checking a whole proposal, setting one cell where you see it. Core's
`model_check.py` marks two of its own claims as wrong (positional fill;
"a refusal is kept on the step, never raised").

**A caution about core's tutorial.** `tutorial/tutorial.py` reports 117 ✓
of 118, but it imports `Kernel` from `simple_steps_core`, which at this pin
is still **1.x's** (as `capabilities.py` says). It isn't evidence for 2.0.

---

## 2. The app today, against §1

| Piece | Today | On 2.0 |
|---|---|---|
| `/api/parse_formula` (`operation_formula`) | the 1.x reader: a step "runs over" an input | refuses valid 2.0 per-row formulas: "pass the data to apply it to, or a step reference to wire it" |
| The parts (`FormulaParts`) | `tool`, `modifiers` [{kind, params}], **`input`**, `arguments`, `inputs` | `tool`, `modifiers` by **class and word**, an argument **binding per parameter**, no `input` |
| `/api/modifiers` | 1.x's verbs (map, filter, collapse, …, as a flat list) | `Describe.words`: four classes and the shorthands |
| `/api/operations` | the 1.x catalog's tools | `Describe.tools`, with parameter types and docs |
| The strip (143 §0.3) | function · applied to · **reads** (writes `input`) | function · how it's applied · each parameter's binding |
| Checking | the backend checks on Enter | `Check` on every edit, nothing recorded |

---

## 3. The plan

**E1. Core's reader behind one backend route.** `POST /api/v2/expression`:
text in; `Check` gives the canonical text and status, and `lang.from_text`
reads that canonical text (it doesn't read shorthand, §1 a2 note). Out come
`written`, `canonical`, the structure as JSON (`tool`, `modifiers` [{`class`, `word`, `args`}],
`arguments` {param: {`pick`: {step, rows, columns}} | {`literal`} |
{`resource`}}, `reads`), the shorthand each modifier group came from, and
`Check`'s status. The places of the parts in the written text (for the
formula map) come from Python's `ast` on the same text. No reading rules in
the app (core reads it).

**E2. Writing.** Parts in, text out. Core prints it (`to_text`); the app
writes the shorthand where one exists (§4 Q2), then `Check`s it. On a
refusal the edit stays in the editor with core's message and fix, as today.

**E3. The strip on 2.0:** *function* (Describe's tools, searchable, keeping
the arguments the new tool also takes: 143 A1) · *how* (the shorthands:
every row, keep rows, one row to many, combine by…, once) · *one chip per
parameter*: the column it reads (from `GetSheet`'s columns of the step it
reads), a value, or "each row / one value" (143 C10).

**E4. The `fx` panel on 2.0:** two columns (owner, 2026-11-10). Left: Tool,
then Modifiers grouped by class in core's order. Right: Arguments, each with
its binding and the parameter's type and doc. The written and canonical
texts both shown.

**E5. Retire the 1.x reader for 2.0 workflows,** in the step editor and the
strip. 1.x workflows keep it until they're moved.

**Asks of core** (to add to [016](../core-proposals/016-app-on-new-core.md)):
the call behind a cell in `CellOf` (`call`, as the Python API has); what
`Undo` undoes after `SetExpression`; `came_from` / `used_by` through
`k.handle`; the structure in `Checked`, so the app doesn't need the reader
(optional, since `lang.from_text` works).

---

## 4. Decisions for the owner

**Decided by the owner, 2026-12-22:** "the formula bar still shows the python
expression, whatever is written for the click. We will make a feature in the
formula UI component to see the full canonical representation. When we click
on particular cells or selected components of the data table it will update
the formula as needed."

- **Q1 decided:** the formula bar shows the Python expression as written, for
  what was clicked. The canonical longhand is a feature of the formula UI
  component, shown on request.
- **A clicked cell shows a trace, not the expression** (owner, 2026-12-22:
  "this is mainly for the user to see what it produces; it's a tracing
  component, it's not actually the expression like the formula bar in Excel
  or any other spreadsheet software"). Clicking a cell or selecting part of
  the table shows, read-only, what produced it: for a per-row step, the
  written text with each per-row binding narrowed to the cell's source row
  (`cell=wf["p"]["j"]` → `cell=wf["p"][1]["j"]`, which core reads back as one
  cell; the row comes from `CellOf.sources`). The step's expression is still
  the one thing edited, and the trace never writes to it. Core's `call` in
  `CellOf` would give the trace directly; until then the app builds it from
  `sources` (an ask of core, §3). This refines 134 R-C: the bar's cell view
  is a trace, unlike Excel's per-cell formula.

| # | Question | Leaning |
|---|---|---|
| Q1 | The formula bar: show what was written (`mod.map()`) or core's longhand (`mod.calls.each_row(), mod.output.place("row")`)? | **Decided:** the written Python expression; the longhand in the formula UI on request |
| Q2 | What the editor writes: shorthand or longhand? | Shorthand where one exists, so a typed formula and an edited one look alike |
| Q3 | Bind every parameter explicitly, or allow a whole step (`wf["p"]`) to fill by column name? | Explicit: positional fill is marked wrong at the pin, and explicit bindings are what the chips show |
| Q4 | "How it's applied": offer the shorthands only, or the four classes too? | Shorthands in the strip; the classes with the canonical view in the formula UI (follows Q1) |

---

## 5. Order

E1 → E3 (the strip, so the Modify gestures can start) → E4 → E5. Each phase
is checked against core with the probes in §6, at each new pin.

## 6. The probes (run 2026-12-22)

- Core's own: `scripts/capabilities.py` (16 ✓ 3 ✗), `scripts/reference_probe.py`
  (54 ✓), `scripts/model_check.py` (42 claims, 2 wrong), `tutorial/tutorial.py`
  (1.x, see §1.5).
- Through `k.handle` with the app's tools (`core2._tools()`): `Check` on the
  texts in §1.1–§1.2, `Snapshot`, `Describe`, `GetCell`, `Undo`. The probe
  scripts were throwaway; the rows above are their output.
