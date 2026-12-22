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

This is rule E0 ([135 §0](./135-cell-editing-rules.md)) seen from the
user's side: entered data is edited as data, and computed data is edited
through what computed it. Both end in the formula bar, which always shows
the expression the edit wrote.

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
