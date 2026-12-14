"""Use the shared isolated worker and the frozen case expectations.

cases.json addresses each auction request by its own `key`; fixtures/scenarios.json
holds the same key -> request map, so the harness hands the candidate the bare
request under `project`. `collections` also covers `collections.abc`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "project", scenarios="key", imports=[
        "__future__", "bisect", "collections", "copy", "dataclasses", "enum",
        "functools", "heapq", "itertools", "math", "operator", "typing",
    ])
