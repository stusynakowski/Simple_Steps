"""
app.py — the main example: every example workflow in one application.

    simple-steps run examples/app.py
    python examples/app.py

Every workflow core holds as an example, and the three made from core's parts
until core holds them (mistakes, local-llm, all-examples: one workflow over
several examples' tools), in one project. All imported, none copied
(``SIMPLE_STEPS.example_apps``). ``runme.py`` checks each through the routes
the UI calls against what core says it should give.
"""

from simple_steps_core import examples

from SIMPLE_STEPS.example_apps import EXTRAS, core_app

app = core_app([*examples.names(), *EXTRAS], project="main", title="All examples")

if __name__ == "__main__":
    app.serve()
