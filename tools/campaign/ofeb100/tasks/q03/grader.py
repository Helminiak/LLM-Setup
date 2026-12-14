"""Grade classify(case) through the shared isolated OFEB worker."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "classify", imports=[
        "__future__", "bisect", "collections", "dataclasses", "enum",
        "functools", "heapq", "itertools", "operator", "typing",
    ])
