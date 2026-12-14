#!/usr/bin/env python3
"""Use the shared isolated worker and the frozen case expectations.

Each case runs its own fixture twice in one isolated process and both returned
plans are compared with the expectations already recorded in cases.json.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(
        __file__,
        None,
        "schedule",
        imports=["__future__", "bisect", "collections", "collections.abc", "copy", "functools",
                 "heapq", "itertools", "math", "operator", "typing"],
    )
