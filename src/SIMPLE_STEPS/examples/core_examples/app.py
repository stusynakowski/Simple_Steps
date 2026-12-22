"""
app.py — core's example workflows as a Simple Steps application.

    simple-steps run examples/core_examples/app.py   # serve it, open the UI
    python examples/core_examples/app.py             # the same, via app.serve()

Nothing here is a copy. The workflows, their tools, resource types and
ready-made resources are core's (``simple_steps_core.examples``), imported;
each workflow is written into ``~/.simple-steps/core-examples/projects/core/``
when the app starts, in core 2.0's saved form (``"core": "2.0"``), so it opens
in core 2.0. They're written outside this folder so they never ship as the
app's own files. Core records what every step should give
(``examples.compare``): what the UI shows can be checked against it.
"""

import json
from pathlib import Path

from simple_steps_core import examples

from SIMPLE_STEPS import App

WORKSPACE = Path.home() / ".simple-steps" / "core-examples"
PROJECT = WORKSPACE / "projects" / "core"


def _unique(items):
    return list({id(x): x for x in items}.values())


def write_workflows() -> None:
    """Each of core's examples as a workflow file, rewritten only if core's changed."""
    PROJECT.mkdir(parents=True, exist_ok=True)
    for name in examples.names():
        path = PROJECT / f"{name}.simple-steps-workflow"
        text = json.dumps(examples.saved(name), indent=2) + "\n"
        if not path.exists() or path.read_text() != text:
            path.write_text(text)


_all = [examples.get(name) for name in examples.names()]
write_workflows()

app = App(
    tools=_unique(t for e in _all for t in e.tools),
    resources=_unique(c for e in _all for c in e.types),
    loaded={k: v for e in _all if e.loaded for k, v in e.loaded().items()},
    workspace=str(WORKSPACE),
    title="Core's examples (core 2.0)",
)

if __name__ == "__main__":
    app.serve()
