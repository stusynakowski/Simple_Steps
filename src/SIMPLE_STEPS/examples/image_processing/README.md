# Image processing — a folder of images as a resource

A folder of images is a **resource**: not data itself, but something tools read from. Its images ship with core.

```bash
simple-steps run examples/image_processing/app.py   # serve it; open a workflow and press Run Workflow
python examples/runme.py                    # check every example through the UI's routes
```

| workflow | what it shows |
|---|---|
| `images` | a resource's tools as sources, images in cells, per-image measures, a film strip built row by row |

The workflows, tools and resources are core's, imported, not copied: their
source, with each tool's docstring, is `simple_steps_core/examples/images/` in simple-steps-core
(`pip show simple-steps-core` says where it's installed). The app writes the
workflows to `~/.simple-steps/examples/image_processing/` when it starts, in core
2.0's syntax.
