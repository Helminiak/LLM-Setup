from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "rotations", scenarios="scenario",
              imports=["collections", "fractions", "math", "random", "itertools"])
