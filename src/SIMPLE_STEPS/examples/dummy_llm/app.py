"""
app.py — Dummy LLM: resources.

    simple-steps run examples/dummy_llm/app.py   # serve it, open the UI
    python examples/dummy_llm/app.py             # the same, via app.serve()

Its workflows, tools and resources are core's (``simple_steps_core.examples``),
imported, not copied (``SIMPLE_STEPS.example_apps``). Open a workflow from the
file explorer and press Run Workflow; ``examples/runme.py`` checks that the UI
gives what core says each step should.
"""

from SIMPLE_STEPS.example_apps import core_app

app = core_app(['resources', 'local-llm'], project="dummy_llm",
               title="Dummy LLM: resources")

if __name__ == "__main__":
    app.serve()
