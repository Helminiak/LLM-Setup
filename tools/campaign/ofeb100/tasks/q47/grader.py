"""Use the shared isolated worker and the frozen case expectations."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases

if __name__ == "__main__":
    run_cases(__file__, None, "queue_economics", imports=['__future__', 'collections', 'copy', 'dataclasses', 'functools', 'itertools', 'math', 'operator', 'statistics', 'typing'])
