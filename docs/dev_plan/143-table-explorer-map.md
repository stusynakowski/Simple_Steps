# 143 — The data table: a feature map

**Status:** map, with its shape decided (owner, 2026-12-21, §0). An isolated
map of the data table's features, for a spreadsheet-like experience. It
lists what is built, what an existing plan already covers, and what nothing
covers yet. What is still open is in §4.

Read on 2026-12-21: `DataOutputGrid.tsx` (1,065 lines), `SelectionInspector.tsx`,
and plans [131](./weekend_developments/131-explore-widgets.md),
[133](./133-step-and-data-ux-notes.md), [134](./134-step-by-example-grid.md),
[135](./135-cell-editing-rules.md), [137](./137-ui-components.md),
[138](./138-runs-and-big-data.md), [139](./139-interactive-panels.md).

---

## 0. Decided: a toggle, a selection component, and analytics apart

Owner, 2026-12-21:

> Q1: "yes the analytics would be an extra but i want there to be toggle
> between table inspection and table editing … table analytics would be a
> vertical ellipses popover for analytics."
>
> Q2–3: "we can have the data selection component with a feature for
> creating a new step but the data analytics tool would be an isolated
> inspection component the user can use to explore without disrupting the
> main flow."

The table has three parts, each with one job:

| Part | Where | What it does | Changes the workflow? |
|---|---|---|---|
| **Inspect ↔ Edit toggle** | the data header | **Inspect:** look, select, trace. **Edit:** type values or change the expression | Edit only, and only through the step's **one** expression ([one step, one expression](../design_principles/one_step_one_expression.md)) |
| **Selection component** | on a selection (its tab and the selection inspector) | see what is selected; **create a new step from the selection** | Only by adding a new step. The step you selected from is untouched |
| **Analytics** | a **⋮ (vertical ellipsis) popover** on the data header | an isolated place to explore: sort, filter, search, profile, plot | **Never.** It doesn't disrupt the main flow |

**What this replaces.** The three modes built on 2026-11-25 (`TableMode` =
`view | edit | modify`) become a two-state toggle. "Edit values" and
"Modify formula" are one Edit, where **the cell decides what editing
means**, by rule E0 ([135 §0](./135-cell-editing-rules.md)):

- A cell that comes from a literal (`table[mod.source()](data={…})`, `=7`)
  takes a typed value.
- A computed cell opens the expression instead, with the cell's own call
  shown (134 R-C).

Analytics is an extra, not a mode.

### 0.1 Edit: two kinds of cell, one expression (owner, 2026-12-21)

> "for data entry (basically modifying the json script this will update the
> formula still. however for operations that produce something … a function
> output … we will allow the user to modify the expression (apply to the
> full column change the function etc. however we are still just modifying
> the expression"

Every edit rewrites the step's expression and nothing else; the grid never
holds a value of its own. What an edit can do depends on where the cell's
value comes from:

| The cell holds | Editing it means | Example: the cell | Example: the expression after |
|---|---|---|---|
| **Entered data**: a literal in the expression (its JSON-like data) | changing that literal: type a value, add a row or a column, rename a column, paste a block, clear | `temp_c` row 1: `38.2` → `38.6` | `=table[mod.source()](data={"name": ["Ada", "Ben"], "temp_c": [36.6, 38.6]})` |
| **A function's output**: computed by a tool | changing the expression that computed it: a different function, other arguments, another input column, applied to one row or the whole column | `f` row 0: `to_f(temp_c=38.2)` | `=to_f[mod.map()](wf["p"])`: on every row of `p` |

For a function's output, the edits people make most (from Excel's habits):

- **See the call behind the cell.** Selecting it shows its own call,
  `to_f(temp_c=38.2)`, with the step's expression (134 R-C).
- **Change the function.** Pick another tool and keep the same input.
- **Change an argument.** A literal (`limit=37`) or the column it reads.
- **Apply to the whole column, or to one row.** One row is the call on a
  pick (`wf["p"][1]`); the whole column is `mod.map()` over the step. This
  is Excel's fill-down, done once in the expression rather than copied cell
  by cell.

**From the owner's review of the mock-up (2026-12-21):**

- **Entered data in Edit:** clicking any cell edits it, and the headers are
  editable. The **+ row** and **+** column controls stay as they are.
- **A function's output in Edit:** its cells are never typed into. You
  change the expression at the top. The formula bar becomes editable, and a
  few small tools sit around the grid, over the column: the function, how
  it's applied (every row `map`, keep rows `filter`, one row), and what it
  reads. Its header names the column (`mod.name`). A separate pop-up
  formula editor was too busy and is gone.
- **Inspect:** selecting cells, rows (from `#`) and columns (from their
  headers) works as before.

This is rule E0 ([135 §0](./135-cell-editing-rules.md)) seen from the
user's side: entered data is edited as data, and computed data is edited
through what computed it. Both end in the formula bar, which always shows
the expression the edit wrote.

### 0.3 What the toggle governs (owner, 2026-12-21)

> "this is for the data only which when modifying or editing will always
> modify the function … the formula is always editable … i want the
> editing/modifying mode features to only be present when the toggle is
> set … i like it as two views … a modify operation only for steps that
> have a valid expression … inspection is mainly just for quick overview
> and outside analysis"

- **The toggle is about the data table only.** The formula bar is always
  editable, whatever the toggle says. Any edit made in the table still
  rewrites the step's expression.
- **Inspect** is for a quick overview, and for analysis on the side
  (Analytics `⋮`). No editing controls show.
- **Edit/Modify controls appear only when the toggle is set**: typing into
  cells, editable headers, + row, + column, paste, and the three-part
  toolbar over a function's column. In Inspect none of them are drawn.
- **Two views, one implementation:** the toolbar over the column and the
  `fx` formula panel both stay, on the same parts.
- **Modify is offered only for a step with a valid expression.** It is for
  adjusting a working expression until its output is what the user wants
  (a different function, how it's applied, what it reads). A step whose
  expression isn't valid yet is fixed in the formula bar first.

Read from the owner's words, to confirm: the toggle's second state is
**Edit** on entered data (and on an empty step) and **Modify** on a
function's step. On a function's step whose expression isn't valid it is
greyed out, saying why (as `modeBlocked` does today: "no formula yet").
**Confirmed by the owner, 2026-12-22.**

**Built 2026-12-22 (branch `function-data-ui`, first slice):**
- The View / Edit values / Modify formula menu is gone. The data header
  carries a two-state toggle, **Inspect ↔ Edit** on an empty step and
  **Inspect ↔ Modify** on a function's step. It is greyed out, with the
  reason, when the step is locked or core says its expression is
  `invalid`. **Analytics** sits alone behind **⋮** (`more_vert`).
- On Modify, **the function strip** sits over the table: *function ·
  applied to · reads*. It is `ToolEditor` with `view="strip"`: the same
  parse, the same `write`, the same tool list and `withChosenVerb`, so
  there is one editor with two views (Q12). A step that isn't a single
  tool call (a value, a copy, a pick, several inputs, or one that doesn't
  parse) gets a note pointing to the formula bar instead.
- **Edit on entered data, built the same day.** Entered data is
  `to_rows[mod.source()](data={col: [...]})`. `to_rows` now also takes the
  dict itself, so 135 E3's `table` tool isn't a second tool. Run against
  core 2.0: it gives typed columns, a blank cell comes back absent, and
  columns of unequal length fail, so the editor pads them. `DataEditor`
  replaces the grid while Edit is on: cells and column names take typing,
  + adds a row or a column, and × on hover removes one. Each change
  rewrites the expression and stages it; switching back to Inspect runs the
  step once. An empty step starts as one blank cell, and `=…` typed there
  is still a formula (this replaces `CellInput`). **Still to do:** paste,
  undo, and per-type cell editors.

### 0.2 The yardstick: Streamlit's data editor (owner, 2026-12-21)

> "think of the data editor in streamlit its still light weight but has
> enough functionality to be useable and useful"

`st.data_editor` (built on the open-source Glide Data Grid) is the bar:
small, but enough to use. What it offers, from memory of its documented
features, not checked against its latest release:

| `st.data_editor` | Here | Status |
|---|---|---|
| Click or type to edit a cell; Enter, Tab, arrows; Esc cancels | Edit on a literal cell | Empty step's one cell built; the rest **missing** |
| An editor per column type: text, number, checkbox, select (fixed choices), date/time | Edit on a literal cell, by core's column type | **Missing** |
| `num_rows="dynamic"`: an empty row at the bottom to add one; select rows and press Delete | Add or delete a row of the literal | Planned, 135 |
| Copy and paste blocks to and from Excel or Sheets | Copy as TSV (Inspect); paste a block (Edit) | **Missing** |
| Undo and redo | The expression's history | **Missing** |
| Click a column header to sort (the view only) | Analytics, not the grid (§0) | **Missing** |
| Column menu: sort, pin, hide, format | Analytics | **Missing** |
| Resize columns | Built | Built |
| Search (toolbar or Ctrl+F) | Analytics | **Missing** |
| Toolbar: download CSV, search, full screen | Download: **missing**; full screen: the step's Maximize | Partly |
| `disabled` columns are read-only | Computed cells: they open the expression instead (§0.1) | Planned, 135 |
| `column_config`: label, help text, number/date format, min/max/step, required, default | Argument widgets declared beside a tool (137); formats per viewer | Planned, 137 |
| Image, link, progress, list, sparkline columns | Rich cells (`cell_types.py`) | Built, other kinds |
| Returns the edits as a diff: `edited_rows`, `added_rows`, `deleted_rows` | **This is how an edit becomes the expression:** the diff applied to the literal's data | **Missing**, and the key piece for Edit |
| Scrolls large tables smoothly (canvas, virtualised) | Pager today | 138, Q4 |

**What carries over is its model, not only its features.** Streamlit keeps
the data in the script and the grid sends back a diff. Here the expression
is the script: a grid edit is a diff (`edited_rows`, `added_rows`,
`deleted_rows`) applied to the literal's `data={…}` in the expression,
which is then staged as any edit is. That keeps E0 and one expression.

**A clickable mock-up** of §0–§0.2, outside the app:
[Simple Steps Table Editor](https://claude.ai/artifact/Y9dmsHmaob3MUY1ybR1Mc4)
(2026-12-21). Its formula notation for picks is illustrative.

**Adopt or build (§4 Q10).** Glide Data Grid is a React component under the
MIT licence. Adopting it would bring keyboard handling, copy and paste,
undo, fill, column resize and virtual scrolling at once. The cost is
re-attaching what our grid adds on top: picks and reference marks, the
selection inspector, staged previews, lineage, rich cells. A small spike in
isolation would settle it before either path is chosen.

**How the parts divide the work.**
- **Keeping a result** goes through the selection component: select part of
  the table, then create a step from it.
- **Analytics** is for looking only. It offers no "make it a step"; to keep
  something seen there, select it in the table.
- **Inspect** stays plain. Sorting, filtering and searching live in
  Analytics, not on the grid.

**Read from the owner's words, to confirm (§4 Q7):** Analytics works on its
own view of the step's data, inside its popover (or pulled off as a window,
like the inspector). The grid itself is never re-sorted or filtered by it.

---

## 1. The map

```mermaid
mindmap
  root((Data table))
    Inspect and Edit toggle
      Inspect: look, select, trace
      Edit: values or the expression
      The cell decides by E0
    Selection component
      Cell, row, column, block, all
      Its pick text
      Summary: count, sum, mean, min, max
      Copy values or the pick
      Create a new step from it
      Inspector: pull off, expand
    Analytics, behind the ⋮
      Sort and filter its own view
      Search the table
      Hide and reorder columns
      Distinct values of a column
      Column profile: nulls, distinct, histogram
      Quick plot
      Never changes the workflow
    Navigate
      Keyboard: arrows, Tab, Enter, Home, End
      Ctrl+arrow jumps to the edge
      Sticky column header and # column
      Go to row
      Pager or virtual scroll
    Read
      Types in the headers
      Resize and fit columns
      Expand a cell, wrap
      Number and date formats
      Colour by value
      Rich cells: image, plot, table, JSON
      Cell states: pending, failed, empty
    Trace
      A cell's own call
      Lineage gutter left of #
      Hover a row to light its sources
      What reads this step
      What changed since the last run
    Edit
      Type into a literal cell
      Add a row or a column
      Rename a column
      Example row then fill down: map
      Paste a block as a literal table
      Undo and redo
      Why a cell is read-only
    Scale
      Staged compact preview
      Big data on disk
      Images loaded when seen
      Size unknown until run
```

---

## 2. Every branch: built, planned, missing

**Built** is in the app today. **Planned** names the plan that already
covers it. **Missing** has no plan yet; these are the gaps.

### 2.1 Inspect ↔ Edit toggle

| Feature | Status | Note |
|---|---|---|
| A mode switch on the data header | Built, as three modes | becomes a two-state toggle (§0) |
| Edit: type into the empty step's one cell (`=7`, `="a"`, `=…`) | Built | Enter stages |
| Edit: literal cells editable, computed cells open the expression (E0) | Planned, 135 | |

### 2.2 Selection component

| Feature | Status | Note |
|---|---|---|
| Select a cell, row, column, block or the whole table; Shift, Ctrl/⌘, drag | Built | |
| The selection's tab opens the inspector (pull off, expand, minimize) | Built | |
| `wf["step"]` in the header picks the whole step | Built | |
| While writing a formula, a selection is inserted as a pick | Built | |
| The tab shows the pick it stands for (`wf["s"][1]["n"]`) | **Missing** | 133 §4 proposed it |
| Summary of the selected numbers: count, sum, mean, min, max | **Missing** | Excel's status bar; all in the browser for a loaded page |
| Copy the values as TSV (pastes into Excel or Sheets) | **Missing** | the first thing a spreadsheet user tries |
| Copy the pick text | **Missing** | for pasting into another formula |
| **Create a new step from the selection** | **Missing** | §0. The new step's expression is the pick, e.g. `=wf["s"][0:10]`, inserted after this step |

**Header selection selects data, and names do the referencing (owner,
2026-12-22).** Selecting a column or a row from its header selects only the
cells that hold data, never the header itself. A header is referred to by its
name in the binding (`wf["p"]["temp"]`, `wf["p"][3]`), which settles which
column is meant (the ambiguity in 133 N4 / 130). Renaming is a modifier, so it
is written into the expression like everything else. Run at `v2.0.0a2`, through
`Check`:

| Rename | Written | Check |
|---|---|---|
| this step's output column | `extract_json[mod.map(), mod.output.rename("val")](cell=wf["p"]["j"], path="a")` | staged |
| another step's columns | `core.rename[mod.calls.once()](table=wf["p"], to={"j": "json"})` | staged |
| as a table-verb shorthand | `core.take[mod.rename(to={…})](…)` | refused: "rename takes columns, not 'to'" |

**Rows: decided (owner, 2026-12-22).** Core gets no row names. A row keeps
its id and its index, as now (130 R1). To label rows, the user adds a column
that identifies them, an ordinary data column. No ask of core.

### 2.3 Analytics (the ⋮ popover)

Isolated: it reads the step's data and changes nothing (§0).

| Feature | Excel has it | Status |
|---|---|---|
| Sort its view by a column | yes | **Missing** |
| Filter its view by value or condition | yes (AutoFilter) | **Missing** |
| Search the table for text, with matches marked | yes (Ctrl+F) | **Missing** |
| Hide and reorder columns in its view | yes | **Missing** |
| A column's distinct values with counts | yes (filter list) | Planned, 131 (`value_counts`) |
| Column profile: type, nulls, distinct, min/max, histogram | no (Power Query has it) | Planned, 131 (`describe`) |
| Quick plot | yes (Recommended Charts) | Planned, 131 (`plot`, `heatmap`) |

131 builds its widgets as tools that can also become steps. With §0,
Analytics runs them on the side only; whether 131's "make it a step" option
stays is §4 Q8.

### 2.4 Navigate

| Feature | Excel has it | Status |
|---|---|---|
| Arrow keys, Tab, Enter, Home and End move the active cell | yes | **Missing**: the grid has no keyboard handling except the empty cell's input |
| Shift+arrow extends the selection; Ctrl+arrow jumps to the data's edge | yes | **Missing** |
| Column headers and `#` stay in view while scrolling | yes (freeze panes) | **Missing**: only the data header (`wf["step"]`) is sticky |
| Go to a row number | yes (Ctrl+G) | **Missing** |
| Pages of rows | no | Built (`Pager`) |
| Continuous (virtual) scrolling over a big table | yes | **Missing**; see 138 for the data side |

### 2.5 Read

| Feature | Status | Note |
|---|---|---|
| Core's type under each column name | Built | |
| Drag to resize a column; double-click to fit | Built | |
| Double-click a cell to see all of it, wrapped | Built | |
| Number formats (decimals, thousands, %, dates), per viewer | **Missing** | never changes the value |
| Colour by value (heat, negatives in red), per viewer | **Missing** | could live in Analytics |
| Rich cells: image, Plotly, table, JSON, text | Built | `cell_types.py`; more kinds in 137 |
| Cell states drawn: pending, failed, empty, staged | Built | |
| Staged table compact: first rows, ⋮, last row | Built | |

### 2.6 Trace

| Feature | Status |
|---|---|
| A cell's own call, e.g. `to_f(temp_c=38.2)` (core's `k.cell`) | Planned, 134 R-C |
| Lineage gutter left of `#`, behind a toggle in the data header | Planned, 133 §2: core has it; the app doesn't pass it on yet |
| Hover a row's `#` to light the rows it came from | Planned, 133 §4 |
| What reads this step (the inspector's "Outputs") | Placeholder in the inspector |
| What changed since the last run (changed cells marked) | **Missing** |

### 2.7 Edit

| Feature | Status |
|---|---|
| Type into a literal cell | Planned, 135 |
| Add a row or a column; name a column | Planned, 135 (abilities 2, 3) |
| One example row, then the same call down every row (map) | Planned, 134 |
| Paste a block into an empty step, as a literal table (E0-safe) | **Missing**; follows 135 E3 |
| Undo and redo (the expression's history) | **Missing** |
| A read-only cell says why ("computed by `to_f`; edit the formula") | **Missing**: E0 needs the message |
| The grid edits the expression two-way | Owner's note, not planned (2026-11-25) |

### 2.8 Scale

| Feature | Status |
|---|---|
| Staged steps drawn compactly | Built |
| Runs that never block the app; outputs on disk | Planned, 138 |
| Images loaded only when seen | Planned, 138 |
| Download a step as CSV or Parquet | **Missing** in the grid; [127](./weekend_developments/127-file-io.md) covers exports as steps |

---

## 2.9 The mock-up against the app: one home for each piece

The [mock-up](https://claude.ai/artifact/Y9dmsHmaob3MUY1ybR1Mc4) was built
apart from the app, so some of its pieces duplicate what the app already
has. Read against `DataOutputGrid.tsx`, `OperationColumn.tsx` and
`ToolEditor.tsx` on 2026-12-21. **Keep** means the app already does it;
**Change** means the app has it differently; **New** means nothing in the
app does it.

| Piece | The app today | The mock-up | Path |
|---|---|---|---|
| Select a column from its header; a row from its `#` | Yes, with drag across headers or `#` cells | Yes, with Shift-click | **Keep** the app's (owner: header selects the whole column, `#` the whole row) |
| `#` header | Selects the `#` column | Selects the whole table | **Keep** the app's; `wf["step"]` already selects the whole table |
| Mode switch | A menu on the data header: View / Edit values / Modify formula | A two-state toggle: Inspect / Edit | **Change**: two states, as a toggle (§0) |
| Edit: typing into cells | Only the empty step's one cell (`CellInput`) | Any cell of entered data, Enter/Tab to move on | **Change**: grow `CellInput` to every literal cell (needs 135 E3's literal table) |
| Edit: headers, + row, + column, paste, undo | No | Yes | **New** (owner likes + row / + column) |
| A function's output in Edit | "Modify formula" focuses the formula bar | Cells refused; formula bar editable; a toolbar over the column | **Change**: "Modify" becomes Edit on a function's step |
| **The three-part toolbar**: function · applied to · reads | The formula panel (`fx`, `ToolEditor`): Tool + Modifiers ┆ Arguments, below the formula bar | A one-line strip over the column | **Change, not new**: the same three parts as the formula panel, shown compactly over the column. It must reuse `ToolEditor`'s parts (`partsForTool`, `explicitModifiers`, the verbs), so there is one editor with two views, not two editors (owner likes it) |
| Formula bar | Always editable | Editable only in Edit, on a function's step | **Keep** the app's: always editable (Q11) |
| Selection tab | Opens the selection inspector (pull off, expand; Inputs/Outputs placeholders) | Opens a popover: pick, summary, Copy, New step | **Change**: put the pick, summary, Copy and New step *inside* the existing inspector, not in a second popover |
| Analytics `⋮` | No | Search, sort, column profile | **New** |
| "Needs run" after an input changes | Yes (staleness from core) | Imitated | **Keep** the app's |
| Edits since the last run (`edited_rows` …) | No | Shown under the formula | Mock-up only: it shows the model. The formula itself is what changes |

**What this untangles.** Three things in the mock-up are already the
app's, just drawn differently: the selection inspector, the formula panel,
and the formula bar. The work is to give them new places and shapes, not
to build them twice. What is truly new is small: full editing of entered
data (cells, headers, rows, columns, paste, undo), and Analytics.

## 3. What to look into first

Ordered by how much each makes the table feel like a spreadsheet, against
its cost. None needs core.

1. **The Inspect ↔ Edit toggle and the ⋮.** Turn today's three-mode switch
   into the two-state toggle and add an empty ⋮ popover. This sets the shape
   everything else hangs on, and it's small.
2. **Keyboard and copy.** Arrows, Tab, Enter and Shift+arrow, plus copy as
   TSV. This is the largest gap a spreadsheet user meets, all frontend.
3. **The selection component: its pick text, its summary, "create a new
   step".** The pick text and the summary are cheap. The new step is one
   insert with the pick as its expression.
4. **Analytics, first contents:** sort, filter and search of its own view,
   then 131's profile and plot.
5. **Sticky column headers and `#`.**
6. **Edit: paste a block into an empty step.**

The lineage gutter (133) and a cell's own call (134 R-C) stay the most
valuable Trace features. Both wait on the backend passing on what core
already returns.

---

## 3.5 Modify: Excel's habits, each one an edit of the expression (owner, 2026-12-22)

> "think of the capabilities when you apply a function in excel but you
> want to modify (change the function itself, change how it's
> orchestrated) … note all of this will modify the expression we write,
> it's just a different way to edit the expression … think hidden subtle
> extensions the user would intuitively get"

**The rule.** Every Modify gesture writes the step's one expression and
nothing else, and the formula bar shows what it wrote. A gesture that can't
be written as a change to the expression isn't a Modify gesture. It becomes
a new step or a condition, and the UI says so in words. **Inspect's
selection looks; Modify's selection changes.** In Modify, a click picks a
*part of the expression* (the function, an argument, a reference, how it's
applied), and its popover offers only what fits that part. Every modifier
and setting stays in the `fx` panel.

### 3.5.1 Excel → here

| Excel | Here: the expression it writes | Status |
|---|---|---|
| Swap the function, keep the parentheses | the tool, with the same arguments | strip: built, but drops the arguments (§3.5.2 A1) |
| Function Arguments dialog | `fx` panel | built; no result preview |
| Coloured reference boxes; drag or resize one | the pick: `wf["p"][0:3]` → `[0:5]` | boxes built (R3); dragging missing |
| `$A$1` ↔ `A1` (F4) | each row's own value `wf["p"]["c"]` ↔ the same for every row | explained in the panel; no toggle |
| Fill down / calculated column | `mod.map()`, one expression for the column | per-row gesture missing |
| `IFERROR(…, d)` | `mod.try_except(default=d)` | core has it; no shortcut |
| `FILTER` / `SORT` / `UNIQUE` (spill) | `filter`, `sort`, `distinct`, `expand` | core has them |
| `SUMIFS`, subtotal, pivot | `collapse(by=…)` | core has it |
| What-if Data Table | `sweep` | core has it |
| Evaluate Formula / F9 | the call behind a cell, from `GetCell`'s `sources` | missing; core is ready (§3.5.3) |
| Paste values | `to_rows[mod.source()](data={…the results…})` | missing; cheap now |
| Exception in a calculated column | not one expression: a condition or a new step | say so |

### 3.5.2 The subtle extensions people will expect without being told

**A. Swapping the function**
1. **Keep every argument the new tool also takes** (by name), and say which
   were dropped. Today `partsForTool` drops them all.
2. **The column keeps its name.** Core names a per-row output after the
   step, not the tool (run 2026-12-22: `to_f` → `label`, still `f`), so
   steps that read it don't break. Keep it that way. Never name an output
   after the tool.
3. **Tools that fit come first:** the selected column's type, recently used.
   A searchable picker, not a long list.
4. **Preview before committing:** the new values ghosted in the column.
   Enter keeps them; Esc goes back.

**B. Applying it to the column (the calculated column)**
5. **Change an argument on one row, see that row, then fill:** "Apply to
   every row" writes it into the one expression.
6. **Double-click a computed cell to open its call**, as Excel does.
7. **The fill handle:** dragging the selection box's corner down a function's
   column means `map`.
8. **One row differs:** say it can't be one expression, and offer "keep rows
   where…" or a new step.

**C. References**
9. **Hovering an argument lights up its column** in the step it reads, and
   the other way round.
10. **The F4-style toggle cycles** each row's own value → the same for every
    row → one cell.
11. **Renaming a column in entered data rewrites `wf["d"]["old"]`** in the
    steps that read it, as Excel renames a Table's structured references.
    Removing a column that's read says which steps read it first.
    (Renaming a step already does this: TEST-UI-004.)

**D. The data editor's keyboard habits**
12. Enter moves down; Enter on the last row adds a row; Tab moves right;
    arrows move; typing on a selected cell replaces it; Delete clears it.
13. Insert a row above or below and a column left or right, not only at the
    end.
14. A column keeps its type: a word typed into a number column is flagged,
    not silently turned into text.

**E. Safety**
15. **Undo and redo** of every expression change. Core has `Undo` / `Redo`.
    Run 2026-12-22: an `Undo` after `SetExpression` left the step out of
    the snapshot, so check what it undoes before relying on it.
16. **Downstream steps show stale** after a Modify, and one run brings them
    up to date.
17. **A failed cell offers "if it fails, use…"** (`try_except`).

### 3.5.3 What core 2.0 gives, run 2026-12-22

- `GetCell(step, row, column)` → `value`, `state`, `why`, and `sources`
  (`["p[1].temp_c"]`). With the expression's arguments, that is the cell's
  call. No core change is needed for "the call behind a cell".
- **A per-row step binds its arguments to columns:**
  `to_f[mod.map()](temp_c=wf["p"]["temp_c"])`. The 1.x form,
  `to_f[mod.map()](wf["p"])` (a step it "runs over"), is **invalid** in 2.0
  (RP2: "goes over rows, and no argument gives them").
- **Blocker: the app's parser (`/api/parse_formula`) refuses valid 2.0
  per-row formulas.** `extract_json[mod.map()](cell=wf["p"]["j"], path="a")`
  → "pass the data to apply it to, or a step reference to wire it". So the
  `fx` panel freezes on 2.0 per-row steps, and the strip's *reads* writes the
  1.x `input`. Every Modify gesture above needs the step editor on 2.0's
  parts: arguments bound to picks, no "runs over" (142 A4: the step editor
  writes brackets for a step).

---

## 3.6 Modify is a movable popover, a rigid editor (owner, 2026-12-22)

> "Modifying the function should really apply to the entire output; making
> it a popover would help consolidate. You should also be able to modify the
> header (it wouldn't change anything other than the name). Modifying should
> be a movable popover like the examination widget, but it's the tools to
> help you modify the output you are selecting. Think of it as a more rigid
> editor: you are only allowed to modify operations that work."

This replaces the strip over the table (§0.3, 144 E3) for Modify.

- **It modifies the whole output.** The function, how it's applied, what it
  reads and its settings belong to the step, so the popover is about the
  step's output, whatever was clicked to open it. Clicking a cell opens it
  with that cell's trace (144 B5) shown as context; the edits still apply to
  every row.
- **Movable, like the selection inspector.** It opens docked over the
  selection; dragging its title bar pulls it off into a floating window; it
  stays open until closed. The step's formula is shown live in it, the part
  being changed highlighted (145 §0).
- **Rigid: only operations that work.** Every option the popover offers has
  been checked by core first: the tools it can swap to, the ways to apply it,
  the columns each parameter can read, the values a setting takes. Options
  core refuses aren't shown (a count says how many were left out and why, on
  request). So every click writes a valid formula. **Free editing stays in
  the formula bar**, where an edit core refuses is shown with its error and
  corrected there (145 §2.6). The popover is the safe path; the bar is the
  free one.
- **The header: rename only.** In Modify, clicking an output column's header
  opens the popover at **Output**: its name. Renaming writes
  `mod.output.rename("…")` (a function step) or `core.rename(…)` (a table);
  it changes the name and nothing else.
- **Sections, in order:** Function · Applied to · Reads (one row per data
  parameter: step, column, each row ↔ one row) · Settings (the other
  parameters, typed) · Output (the column's name; "if it fails, use…").

**Refined by the owner, 2026-12-22:** "Inspect will still take the grid
selection popover, where we can add the analytics features. Modify will be
like this, but grid-like as the inspect widget, and will enable valid
modifications. Editing cells in the table will work as you defined. Anything
that provides a minor change that we know will be correct if we rerun will
be fine to edit."
- **Inspect:** the selection inspector, as today; Analytics joins it there.
- **Modify:** the same widget as the inspector (docked over the selection,
  pulled off by its title bar, the selection shown as a grid), with the
  valid changes beside the grid. The output's header in that grid is
  renamed in place.
- **Edit:** typing into entered data's cells, as §0.1 and the mock-up's Edit
  board define.
- **The test for what Modify offers:** a change core accepts now and that
  we know will be correct when the step runs again (a rename, a setting core
  accepts, a column of the right type, a swap core accepts). Anything else
  goes through the formula bar.

**Less at once (owner, 2026-12-22: "still too busy, we are showing too many
parameters at once and it's overwhelming, but right idea").** The Modify
widget shows the step as **one sentence of chips**: "Runs [extract_json] on
[every row] of [raw · json] with [path "a"]". Only parameters that are set
appear; ones left at their defaults don't. Clicking a chip opens that part's
choices alone (a short, searchable list of what fits), and the rest stay
closed. "If a row fails" appears only when a row has failed, as one line
with a link. The grid of the selection stays on the left.

**What core gives, run 2026-12-22 at a2:**
- Checking candidates: `CheckProposal` takes about 28 ms a candidate, so one
  route can check a few dozen options in under 2 s. That route (the
  options of one part, each checked: `POST /api/v2/options`) is the
  backend's share.
- Core's check is static: "works" means core accepts it before running.
  With tools that declare typed parameters it refuses `RF3`, `R7`, `R19`
  and, once the step it reads has run, `C2`. Tools without declared
  parameters (core's table-tools examples) pass nearly everything.
- **A rename re-runs the tool.** `bump[mod.map(), mod.output.rename("y")]`
  after a run: the step goes stale and running it called the tool 3 more
  times for 3 rows. **Ask of core:** a change to the output's name only
  relabels the stored result.

## 3.7 Building it: fixes on what's there, not a redesign (owner, 2026-12-22)

> "The concepts are there, just don't disrupt too much of what we have; it's
> more fixes and cleanup than a complete redesign of what we have so far."

The mock-up (Inspect, Edit, Modify boards) is the direction. Each piece lands
as a small change to the component that already does the job:

| # | Fix | On | Change |
|---|---|---|---|
| X1 | Modify opens the inspector's shell | `SelectionInspector` | a Modify body in the same docked / pull-off widget; the strip over the table (`ExpressionStrip` in `editBar`) moves into it, its widgets reused |
| X2 | The step as one sentence of chips | `ExpressionStrip` | lay its existing widgets out as "Runs [tool] on [how] of [reads] with [set ones]"; one chip open at a time; defaults hidden |
| X3 | Only options that work | backend `core2` + `ExpressionStrip` | `POST /api/v2/options`: one part's candidates, each `CheckProposal`ed; the chip lists only those |
| X4 | Header renames in Modify | `DataOutputGrid` header | a click on the output's header in Modify opens X1 at its name; writes `mod.output.rename` |
| X5 | Edit looks like the grid | `DataEditor` CSS | cells read as text until focused; the type under each header name; the × on hover moves into a header / row-number popover |
| X6 | Add row / column as placeholders | `DataEditor` | the + buttons become a faint last row ("Type to add a row") and column |
| X7 | A typed value that doesn't fit its column | `DataEditor` | an amber corner and one line under the table |
| X8 | Widgets follow the bar as you type | `OperationColumn` | the strip / Modify read the bar's live text, not the saved formula (145 §0) |
| X9 | Colour only for state | `ToolEditor.css`, `OperationColumn.css` | part colours removed; red, amber, blue selection, the step's dot |
| X10 | Analytics in the inspector | `SelectionInspector` | later: the ⋮ stays until then |

Order: X8, X5–X7 (Edit fixes), X3, X2, X1 + X4, X9. Each one is small and
shippable alone.

## 4. Questions

| # | Question | Answer |
|---|---|---|
| Q1 | Two modes instead of three? | **Decided:** an Inspect ↔ Edit toggle; Analytics an extra behind ⋮ (§0) |
| Q2 | Where do sort, filter and hide live? | **Decided:** in Analytics, isolated; Inspect stays plain (§0) |
| Q3 | How is a result kept as a step? | **Decided:** from the selection component, as a new step; never from Analytics (§0) |
| Q4 | Pager or continuous scrolling? | Leaning: keep the pager until 138's data side lands, then virtual scrolling |
| Q5 | What does Ctrl/⌘+C copy: values or the pick? | Leaning: values (TSV); the pick from the selection's tab |
| Q6 | Does the selection summary count only the loaded page, or the whole step? | Leaning: the loaded page, saying so; the whole step through Analytics |
| Q7 | Does Analytics show its own copy of the data, leaving the grid as it is? | Leaning: yes, inside its popover or pulled off as a window (§0) |
| Q8 | 131's explore widgets can also be made steps. Keep that, given Analytics never changes the workflow? | Open |
| Q9 | Where does "create a new step" put it: right after this step, or at the end? | Leaning: right after, named from the selection |
| Q10 | Adopt Glide Data Grid (what Streamlit's editor uses), or grow our grid to the same level? | Open: a spike first (§0.2) |
| Q11 | Is the formula bar editable only in Edit, or always (as today)? | **Decided:** always editable. The toggle governs the data table only (§0.3) |
| Q12 | The three-part toolbar over a function's column, and the `fx` formula panel: keep both views, or let the toolbar replace the panel for the common case? | **Decided:** two views, one implementation (§0.3) |
