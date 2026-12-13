from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

IMPORTS = "bisect collections copy dataclasses decimal enum fractions functools heapq itertools json math operator re statistics typing".split()


if __name__ == "__main__":
    run_cases(__file__, None, "assess_portfolio", scenarios="fixture", imports=IMPORTS)
