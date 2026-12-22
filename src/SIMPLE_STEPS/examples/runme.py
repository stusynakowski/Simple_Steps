"""
runme.py — every example workflow, checked through the UI's routes.

    python examples/runme.py

Each workflow of the main example (``app.py``) is listed and loaded from its
project, opened, every step run and read back as the UI does
(``/api/workflow/open``, ``/api/run``, ``/api/view``), and compared with what
core says it should give (``simple_steps_core.examples``). One line per
workflow; exit 1 if any differs. local-llm runs only where Ollama has the
model.
"""

import importlib.util
import sys
from pathlib import Path

from SIMPLE_STEPS.example_apps import check, model_missing

spec = importlib.util.spec_from_file_location("examples_app", Path(__file__).resolve().parent / "app.py")
main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(main)

results = check(main.app, "main")
for name, differs in results.items():
    print(f"{'ok  ' if not differs else 'DIFF'} {name}")
    for d in differs[:5]:
        print(f"       {d}")
if model_missing():
    print(f"skip local-llm: {model_missing()}")
bad = [n for n, d in results.items() if d]
print(f"\n{len(results) - len(bad)}/{len(results)} give what core says, through the UI's routes")
sys.exit(1 if bad else 0)
