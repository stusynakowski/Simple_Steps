"""
app.py — Image processing: a folder of images as a resource.

    simple-steps run examples/image_processing/app.py   # serve it, open the UI
    python examples/image_processing/app.py             # the same, via app.serve()

Its workflows, tools and resources are core's (``simple_steps_core.examples``),
imported, not copied (``SIMPLE_STEPS.example_apps``). Open a workflow from the
file explorer and press Run Workflow; ``examples/runme.py`` checks that the UI
gives what core says each step should.
"""

from SIMPLE_STEPS.example_apps import core_app

app = core_app(['images'], project="image_processing",
               title="Image processing: a folder of images as a resource")

if __name__ == "__main__":
    app.serve()
