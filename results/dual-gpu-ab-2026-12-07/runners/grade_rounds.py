"""Grade every completed ENG card on the board against its hidden suite.

Usage: python3 grade_rounds.py [--board gsq-rco-continuous]
"""
import json
import os
import re
import sqlite3
import subprocess
import sys

BOARD = "gsq-rco-continuous"
DB = f"/home/joe/.hermes/kanban/boards/{BOARD}/kanban.db"
WSROOT = f"/home/joe/.hermes/kanban/boards/{BOARD}/workspaces"
WP = "/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/dualgpu/wp/hidden"

SUITES = {
    "ENG01": ("test_liquidity.py", "liquidity.py"),
    "ENG02": ("test_frame.py", "frame.py"),
    "ENG03": ("test_interval_hidden.py", "interval_set.py"),
    "ENG04": ("test_stats_hidden.py", "stats.py"),
}


def grade(task, ws):
    suite, artifact = SUITES[task]
    if not os.path.exists(os.path.join(ws, artifact)):
        return None, "no artifact"
    r = subprocess.run([sys.executable, os.path.join(WP, suite)],
                       capture_output=True, text=True, timeout=300,
                       env={**os.environ, "WORKER_WS": ws})
    out = (r.stderr or "") + (r.stdout or "")
    m = re.search(r"Ran (\d+) tests", out)
    n = int(m.group(1)) if m else 0
    passed = "OK" in out.splitlines()[-1] if out.strip() else False
    return (f"{n}/{n}" if passed else f"0/{n}"), None


def main():
    c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = c.execute(
        "select id, title, status, assignee, started_at, completed_at, model_override "
        "from tasks order by started_at").fetchall()

    print(f"{'task':22} {'worker':18} {'status':9} {'suite':8} {'wall':>6}")
    totals = {}
    for tid, title, status, assignee, st, en, _ in rows:
        m = re.match(r"(ENG0\d)", title or "")
        if not m:
            continue
        task = m.group(1)
        ws = os.path.join(WSROOT, tid)
        res, err = (None, "not done") if status != "done" else grade(task, ws)
        wall = f"{(en-st):.0f}s" if st and en else "-"
        print(f"{title[:22]:22} {assignee[:18]:18} {status:9} {str(res or err):8} {wall:>6}")
        if res:
            totals.setdefault(assignee, []).append((task, res))

    print()
    for who, rs in totals.items():
        ok = sum(1 for _, r in rs if r.split("/")[0] == r.split("/")[1])
        print(f"{who}: {ok}/{len(rs)} graded runs fully passed")


if __name__ == "__main__":
    main()
