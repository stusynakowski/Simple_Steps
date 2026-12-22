"""
app.py — Basic: core verbs and data manipulation.

    simple-steps run examples/basic/app.py   # serve it, open the UI
    python examples/basic/app.py             # the same, via app.serve()

Its workflows, tools and resources are core's (``simple_steps_core.examples``),
imported, not copied (``SIMPLE_STEPS.example_apps``). Open a workflow from the
file explorer and press Run Workflow; ``examples/runme.py`` checks that the UI
gives what core says each step should.
"""

from SIMPLE_STEPS.example_apps import core_app

app = core_app(['table-tools', 'all-orchestrations'], project="basic",
               title="Basic: core verbs and data manipulation")

if __name__ == "__main__":
    app.serve()
