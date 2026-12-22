# Bad examples — mistakes, and how to fix them

Each case is a step written wrong, next to the same step written right: what Simple Steps does with it (refuses it, or runs it and fails rows), and why. One list of cases in core is the source of both workflows.

```bash
simple-steps run examples/bad_examples/app.py   # serve it; open a workflow and press Run Workflow
python examples/runme.py                    # check every example through the UI's routes
```

| workflow | what it shows |
|---|---|
| `mistakes` | every case written wrong: each refused step stays in the workflow, invalid, saying why; each failing one shows its failed cells |
| `corrected` | every case written right: it all runs |

The workflows, tools and resources are core's, imported, not copied: their
source, with each tool's docstring, is `simple_steps_core/examples/mistakes/ (cases.py)` in simple-steps-core
(`pip show simple-steps-core` says where it's installed). The app writes the
workflows to `~/.simple-steps/examples/bad_examples/` when it starts, in core
2.0's syntax.
