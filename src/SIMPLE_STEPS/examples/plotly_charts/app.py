"""
app.py — Plotly: charts and rich cells.

    simple-steps run examples/plotly_charts/app.py   # serve it, open the UI
    python examples/plotly_charts/app.py             # the same, via app.serve()

Its workflows, tools and resources are core's (``simple_steps_core.examples``),
imported, not copied (``SIMPLE_STEPS.example_apps``). Open a workflow from the
file explorer and press Run Workflow; ``examples/runme.py`` checks that the UI
gives what core says each step should.
"""

from SIMPLE_STEPS.example_apps import core_app

app = core_app(['rich-cells', 'table-filter-chart'], project="plotly_charts",
               title="Plotly: charts and rich cells")

if __name__ == "__main__":
    app.serve()
