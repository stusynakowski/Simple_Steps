# Resource kinds — try the resource column

One resource of every kind, each a deterministic dummy, so you can try the resource column on each.

```bash
simple-steps run examples/resource_kinds/app.py   # serve it; open a workflow and press Run Workflow
python examples/runme.py                    # check every example through the UI's routes
```

| workflow | what it shows |
|---|---|
| `resource-kinds` | five resource types and the ready-made `shared_fs`, each used by a step |

The workflows, tools and resources are core's, imported, not copied: their
source, with each tool's docstring, is `simple_steps_core/examples/resource_kinds/` in simple-steps-core
(`pip show simple-steps-core` says where it's installed). The app writes the
workflows to `~/.simple-steps/examples/resource_kinds/` when it starts, in core
2.0's syntax.
