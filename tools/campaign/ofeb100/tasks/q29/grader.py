from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

IMPORTS = "collections dataclasses fractions functools itertools math operator typing".split()


if __name__ == "__main__":
    run_cases(__file__, None, "reconcile", scenarios="input", imports=IMPORTS)
