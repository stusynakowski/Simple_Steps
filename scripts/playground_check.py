"""
playground_check.py: run the playground's use cases against this checkout.

    python scripts/playground_check.py              every use case, then the known issues
    python scripts/playground_check.py sales-report  only these use cases (known issues still run)

Needs simple-steps-playground cloned next to this repo
(../simple-steps-playground), or its path in SIMPLE_STEPS_PLAYGROUND.
Runs its check.py and known_issues.py with this Python, so they use the app
and core installed here (editable), not the playground's pinned versions.

Exits 1 if a use case differs from what it expects. A known issue still
there doesn't fail the run; one that now works is a workaround to remove.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main() -> int:
    playground = Path(os.environ.get("SIMPLE_STEPS_PLAYGROUND",
                                     REPO.parent / "simple-steps-playground"))
    if not (playground / "check.py").exists():
        print(f"no playground at {playground}; clone "
              "https://github.com/stusynakowski/simple-steps-playground there "
              "or set SIMPLE_STEPS_PLAYGROUND")
        return 1
    checked = subprocess.run([sys.executable, "check.py", *sys.argv[1:]], cwd=playground)
    print()
    subprocess.run([sys.executable, "known_issues.py"], cwd=playground)
    return checked.returncode


if __name__ == "__main__":
    sys.exit(main())
