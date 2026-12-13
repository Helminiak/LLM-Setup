"""Use the trusted parent for fixed expectations and both calls per fixture."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "divergence", imports=[
        "bisect", "collections", "dataclasses", "enum", "functools",
        "heapq", "itertools", "operator", "typing",
    ])
