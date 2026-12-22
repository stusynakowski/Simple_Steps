# Plotly charts — and other rich cells

A cell can hold more than text: a Plotly figure, an image, a whole table. The grid shows each as its type and a summary; open the cell to see it.

```bash
simple-steps run examples/plotly_charts/app.py   # serve it; open a workflow and press Run Workflow
python examples/runme.py                    # check every example through the UI's routes
```

| workflow | what it shows |
|---|---|
| `rich-cells` | images, tables and a figure in cells |
| `table-filter-chart` | a table, filtered, then one bar chart of the rows kept (a fold) |

The workflows, tools and resources are core's, imported, not copied: their
source, with each tool's docstring, is `simple_steps_core/examples/charts/` in simple-steps-core
(`pip show simple-steps-core` says where it's installed). The app writes the
workflows to `~/.simple-steps/examples/plotly_charts/` when it starts, in core
2.0's syntax.
