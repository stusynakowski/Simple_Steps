# Basic — core verbs and data manipulation

The place to start: plain functions, no resources, nothing installed beyond Simple Steps.

```bash
simple-steps run examples/basic/app.py   # serve it; open a workflow and press Run Workflow
python examples/runme.py                    # check every example through the UI's routes
```

| workflow | what it shows |
|---|---|
| `all-orchestrations` | every shape verb, the combine verbs, execution modifiers, verb inference, plain values as sources |
| `table-tools` | the data-manipulation tools: sources, per-row text and analysis, whole-table tools, a caught failure, empty in → empty out |

The workflows, tools and resources are core's, imported, not copied: their
source, with each tool's docstring, is `simple_steps_core/examples/basic/` in simple-steps-core
(`pip show simple-steps-core` says where it's installed). The app writes the
workflows to `~/.simple-steps/examples/basic/` when it starts, in core
2.0's syntax.
