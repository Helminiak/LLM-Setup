"""Use the trusted repeat protocol, including completion and second-call checks."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "reconcile", imports=[
        "bisect", "collections", "copy", "dataclasses", "enum", "functools",
        "heapq", "itertools", "math", "operator", "typing"
    ])
