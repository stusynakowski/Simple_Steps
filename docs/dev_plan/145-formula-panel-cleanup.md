# 145 — The formula panel, cleaned up: simple first, help when stuck, depth on request

**Status:** proposed (2026-12-22). The owner: "the goal is to simplify the
usage with the UI, with features to facilitate correct usage if the user is
having trouble, and extra features for deeper understanding and
configuration. I like tool and data at the top. I like the exploded tree
diagram but it's too busy unless they need it. I don't like the colour, it's
too busy. We will be creating tools with interactive formula UIs and an AI
assistant to propose what they need. This all needs to be organized and
simple at first examination."

Built on 144: the panel reads and writes through core (`/api/v2/expression`),
the same parts as the strip. One model, two sizes.

---

## 0. The rule: the formula and the widgets move together (owner, 2026-12-22)

> "I like seeing the formula update with the changes the user makes. The UI
> components and the formula should be in sync with each other. Making sure
> they are close and bidirectional is important."

- **Widget → formula, at once.** Every change in a widget shows in the
  formula as it's made, and the changed part is highlighted for a moment, so
  the user sees what their click wrote.
- **Formula → widgets, as you type.** Typing in the bar updates the widgets
  as soon as core can read the text (a short pause after the last key), not
  only after Enter.
- **Close.** The formula sits directly above the widgets (`f(x) =` heads the
  panel; in the strip, the bar is just above). Hovering a widget marks its
  part of the formula, and hovering a part of the formula marks its widget,
  using the spans core's parts carry (144 E1).
- **An edit core refuses still shows.** It goes into the formula marked as
  not valid, with core's message and fix (the Fix widget), instead of being
  held back as "not in the formula yet". The user always sees what they did.
  It is saved to the step only when core reads it (as typing is today).

Today, against the rule (run 2026-12-22): the strip and the panel follow the
step's *saved* formula (`OperationColumn` `savedFormula`), so typing in the
bar reaches them only on Enter; and the 2.0 strip holds back an edit core
refuses. Both are fixed in P1.

## 1. What's there today, and what's busy

| Piece | Today | Verdict |
|---|---|---|
| Tabs | Formula, plus a tab per tool card | keep, only when a tool brings a card |
| Helpers row | Infer, Ask, Clean up, Scale, Undo: **all disabled placeholders** | remove until each one works |
| Exploded formula | `f(x) =` the formula, each part coloured, dotted lines to every field | on request only (layer 3) |
| Body | two columns: Tool, Modifiers \| Arguments, a draggable divider | keep two columns, reordered (§2) |
| Modifiers | 1.x's flat verb list, cards per modifier | the shorthand ("how it's applied") up front; the four classes in layer 3 |
| Problems | a list at the bottom | one status line under the header, with core's fix as a button |
| Colour | a colour per part, 92 colour values in the CSS | neutral; colour only means state (§4) |

## 2. Three layers

### Layer 1: at first look (always)

Tool and data at the top. Everything else is folded.

```
 f(x) = extract_json[mod.map()](cell=wf["p"]["j"], path="a")          ⋮
 ──────────────────────────────────────────────────────────────────────────
 Tool                                   │ Data
 [ extract_json            ▾ ]          │ cell   [ p ▾ ][ j ▾ ]  each row
 Parses JSON text and returns a value.  │
 ──────────────────────────────────────────────────────────────────────────
 Applied to                             │ Settings
 [ every row ▾ ]                        │ path   [ "a"      ]
                                        │ + 1 more (fallback)
 ──────────────────────────────────────────────────────────────────────────
 ✓ ready                                                       Ask  ·  Undo
```

- **Top band: Tool | Data.** Data is the arguments that read a step (the
  chips from 144 S5–S7: step, column, each row ↔ one row).
- **Second band: Applied to | Settings.** "Applied to" is the one shorthand
  (map, filter, expand, collapse, pipe, source). Settings are the arguments
  given a value: required and set ones shown; the rest under "+ n more".
- **The two columns are kept** (owner, 2026-11-10), reordered so tool and
  data lead: left = Tool, then Applied to; right = Data, then Settings.
- **One status line:** ready / staged / a problem, in words.
- **The header keeps `f(x) =` and the formula as written** (144 Q1). Plain
  text, no part colours.

### Layer 2: when the user is stuck (shown by the problem, not by a click)

When core refuses or flags the step, the status line opens into:

```
 ⚠ 'p' has no column 'tmp'                    [ Use column "temp" ]  [ Ask ]
   its columns: name, temp, ward
```

- **Core's message and its fix as a button** that writes the fix (core gives
  `fix` with each problem: C2, R7, RF3, R19, …).
- **The field it's about is marked** (an outline on that chip or setting,
  no colour fill).
- **"What it does" in one sentence**, from the parts: "runs extract_json
  once for each row of p, reading its column j". Shown under the status when
  the step is new or has a problem; on request otherwise.
- **Ask** (the assistant): see §3.

### Layer 3: depth on request (from the widget bar, §2.5)

- **Structure:** the exploded tree diagram, as today but monochrome, with
  a highlight only on the part under the pointer.
- **Canonical:** core's longhand, the modifiers grouped by class (input →
  calls → run → output), each word's settings editable. This is where
  `retry`, `time_limit`, `on_failure`, `rename`, `expect` live.
- **Trace:** the selected cell's call (144 B5), read-only.
- **All arguments:** every parameter with its type, default and doc.

## 2.5 The widget bar: how layers 2 and 3 are reached (owner, 2026-12-22)

> "in the formula view we will have a row/column of widgets to help the user
> if needed, and they will be labeled accordingly; we just need to do some
> organization and cleanup."

Layers 2 and 3 aren't hidden behind ⋮. They're **widgets in one labeled
bar** in the formula view. Each one opens one aid in the panel's body and
closes again; none is open at first look except when the step has a problem
(Fix opens by itself). Each widget is an icon (Material Symbols) with its
label next to it, in groups:

```
 f(x) = extract_json[mod.map()](cell=wf["p"]["j"], path="a")
 Help: Fix · Explain · Ask   │   Understand: Structure · Canonical · Trace   │   Configure: All arguments · Modifiers · Tool view
 ──────────────────────────────────────────────────────────────────────────────────────
 Tool | Data
 Applied to | Settings
```

| Group | Widget | Opens | Layer |
|---|---|---|---|
| **Help** | Fix | core's problem and its fix as a button; the field outlined. Opens by itself on a problem | 2 |
| | Explain | what the step does, in one sentence | 2 |
| | Ask | the assistant: a proposal as before → after, Apply / Dismiss | 2 |
| **Understand** | Structure | the tree diagram, monochrome | 3 |
| | Canonical | core's longhand, the modifiers by class | 3 |
| | Trace | the selected cell's call, read-only | 3 |
| **Configure** | All arguments | every parameter, type, default, doc | 3 |
| | Modifiers | the four classes, each word's settings (retry, time limit, rename, expect) | 3 |
| | Tool view | the tool's own UI, when it brings one (137, 139) | 3 |

- **A widget appears only when it can work.** Trace needs a selected cell,
  Tool view a tool that brings one, Ask the assistant. No disabled
  placeholders (today's row of five).
- **Infer, Clean up, Scale** (today's placeholders) join a group when
  built: Infer and Clean up under Help, Scale under Configure.
- **Undo** stays beside the status line, not in the bar: it isn't an aid.
- The bar is the one place new aids are added, so the panel's body stays
  Tool | Data, Applied to | Settings.

## 2.6 Swapping the tool safely (owner, 2026-12-22)

> "I could see there being issues if we change, say, a tool with a bunch of
> different arguments. I'm not sure how to safely handle them."

**Decided (owner, 2026-12-22): "I would just give a parsing error when we
try to update, and we can correct it."** A swap changes the tool and nothing
else. Every argument stays as written; the formula is updated at once (§0),
and core says what doesn't fit (`RF3` "to_upper has no parameter 'path'",
`R7` a required one unbound, `R19` a filter needs a yes/no tool), shown under
the formula with its fix. The user corrects it in the formula or the
widgets. No setting aside, no moving arguments, no guessing.

Undo of the swap is the step's previous text (core's `Undo` at a2 removes
the step, 144 §1). Steps that read it are checked when it runs: at a2,
`CheckProposal` reports only the steps proposed, and a step's columns are
known only after it runs (run 2026-12-22). Ask of core: predict readers'
status from schemas (`lang.plan`), so a swap can say "breaks records" before
a run.

## 3. Room for tools' own UIs and the assistant

- **A tool's own UI** (137, 139: interactive formula UIs) takes the place of
  **Settings** in layer 1, under the same heading, with a small "fields"
  switch back to the generic ones. It writes parts like everything else; it
  never writes text the panel can't read back.
- **The assistant** has one entry point, **Ask**, in the status line. A
  proposal shows as the formula before → after, with **Apply** and
  **Dismiss**. Never applied unasked (owner, 2026-11-10). When the step has a
  problem, Ask is given the problem and core's fix as context.
- **Helpers** (Infer, Clean up, Scale) join the widget bar one at a time,
  each when it works (§2.5).

## 4. Colour

Neutral greys for structure. Colour means state, and only state:
- red: core can't read it, or it's invalid;
- amber: a warning;
- the step's own colour: a reference to that step, as a small dot on a data
  chip, matching the step's box (the one link between panel and grid).

No colour per part. The tree diagram (layer 3) highlights the hovered part
with an outline.

## 5. One model, two sizes

The strip (143, Modify) and the panel are the same parts from
`/api/v2/expression`. The strip is layer 1 squeezed into one line: function ·
applied to · data chips. The panel adds Settings, layers 2 and 3. One set of
widgets (the chips, the tool picker, the "applied to" picker) serves both.

## 6. Decisions for the owner

| # | Question | Leaning |
|---|---|---|
| D1 | Layer 1 layout: two columns, Tool \| Data on top and Applied to \| Settings below, or one stacked column? | Two columns, as above: keeps the 2026-11-10 decision and puts tool and data first |
| D2 | Colour: state colours plus the step's colour on data chips, or no colour at all except errors? | State plus the step's dot: it's the one link to the grid |
| D3 | The tree diagram: the "Structure" widget, its open/closed remembered per browser? | Yes |
| D4 | The helper widgets: one labeled bar, grouped Help · Understand · Configure, each shown only when it works (§2.5)? | **Decided:** a labeled widget bar (owner, 2026-12-22); the grouping is the leaning |
| D7 | The bar as a row under `f(x) =`, or a column down the panel's side? | A row: it reads with the formula above it, and the body keeps its full width |
| D5 | Settings: show required and set ones, the rest under "+ n more"? | Yes |
| D6 | Layer 2 opens by itself on a problem? | Yes, closed again once fixed |

## 7. Order

1. P1: the sync rule (§0) for the strip and the panel; layer 1 on 2.0 parts (shares the strip's widgets), the widget bar with what works today (Structure, Canonical, All arguments, Modifiers), D2, status line.
2. P2: layer 2: fix buttons, the marked field, "what it does".
3. P3: layer 3: Structure (the tree, monochrome), Canonical by class, All
   arguments, Trace.
4. P4: a tool's own UI in Settings; Ask with before → after.

1.x workflows keep today's panel until they're moved (144 E5).
