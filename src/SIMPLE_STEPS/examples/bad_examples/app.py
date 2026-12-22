"""
app.py — Bad examples: mistakes and their fixes.

    simple-steps run examples/bad_examples/app.py   # serve it, open the UI
    python examples/bad_examples/app.py             # the same, via app.serve()

Its workflows, tools and resources are core's (``simple_steps_core.examples``),
imported, not copied (``SIMPLE_STEPS.example_apps``). Open a workflow from the
file explorer and press Run Workflow; ``examples/runme.py`` checks that the UI
gives what core says each step should.
"""

from SIMPLE_STEPS.example_apps import core_app

app = core_app(['corrected', 'mistakes'], project="bad_examples",
               title="Bad examples: mistakes and their fixes")

if __name__ == "__main__":
    app.serve()
