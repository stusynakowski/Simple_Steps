"""
The shipped examples give, through the UI's routes, what core says (spec 010).

TEST-EX-01 covers REQ-EX-003 and REQ-EX-006, TEST-EX-02 REQ-EX-004: the
examples are core's (``simple_steps_core.examples``, imported by
``SIMPLE_STEPS.example_apps``), and ``examples/runme.py`` loads each workflow
of the main example, opens it, runs every step and reads it back the way the
UI does, and compares it with core's record: each mistake goes wrong the way
its case says, each fix runs, and the main workflow over several examples'
tools completes. (Ported 2026-12-22 from each sub-example's 1.x runme.py, when
the examples became core's: dev_plan/142.)

``runme.py`` runs in its own process: one process serves one App.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / "src" / "SIMPLE_STEPS" / "examples"


# ── TEST-EX-01 · REQ-EX-003, REQ-EX-006 · TEST-EX-02 · REQ-EX-004 ───────────

def test_every_example_gives_what_core_says_through_the_ui():
    """REQ-EX-003, REQ-EX-004, REQ-EX-006: every example workflow, run as the
    UI runs it, gives core's record (local-llm only where a model runs)."""
    done = subprocess.run([sys.executable, str(EXAMPLES / "runme.py")],
                          capture_output=True, text=True, timeout=900)
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-2000:]
    assert "give what core says, through the UI's routes" in done.stdout
    for name in ("table-tools", "corrected", "mistakes", "all-examples"):
        assert f"ok   {name}" in done.stdout, name
