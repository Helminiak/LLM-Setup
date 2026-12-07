"""Hermetic tests for scripts/kanban_dispatch_tick.sh (PR #42 review findings 3 and 4).

A fake `hermes` in a temporary directory stands in for the CLI via HERMES_BIN, and all state goes
under a temporary QG_STATE_DIR. Nothing here touches the real board, the real state directory or a
timer.
"""
import fcntl
import os
import shutil
import stat
import subprocess
import tempfile
import textwrap
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TICK = os.path.normpath(os.path.join(HERE, "..", "..", "scripts", "kanban_dispatch_tick.sh"))

FAKE = textwrap.dedent("""\
    #!/usr/bin/env bash
    # args: kanban --board B <list|dispatch> ...
    cmd="$4"
    echo "$cmd" >> "$FAKE_DIR/calls"
    if [ "$cmd" = list ]; then
        [ -n "${FAKE_LEASE_DURING_LIST:-}" ] && echo "qual-run-7" > "$QG_STATE_DIR/qualification.lock"
        printf '%b' "${FAKE_LIST_OUT:-}"
        exit "${FAKE_LIST_RC:-0}"
    fi
    if [ "$cmd" = dispatch ]; then
        [ -e /proc/self/fd/9 ] && echo "fd9-inherited" >> "$FAKE_DIR/calls"
        printf 'dispatched:\\n  - t_aaa -> w1\\n  - t_bbb -> w2\\n'
        exit 0
    fi
    """)


@unittest.skipUnless(shutil.which("flock") and shutil.which("bash"), "needs bash and flock")
class DispatchTick(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tick-test-")
        self.state = os.path.join(self.tmp, "state")
        self.fake = os.path.join(self.tmp, "hermes")
        with open(self.fake, "w") as f:
            f.write(FAKE)
        os.chmod(self.fake, os.stat(self.fake).st_mode | stat.S_IXUSR)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tick(self, **env):
        e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "QG_STATE_DIR": self.state,
             "HERMES_BIN": self.fake, "FAKE_DIR": self.tmp, "KANBAN_BOARD": "test-board",
             "TICK_LIST_TIMEOUT": "10", "TICK_DISPATCH_TIMEOUT": "10"}
        e.update(env)
        p = subprocess.run(["bash", TICK], env=e, capture_output=True, text=True, timeout=30)
        return p

    def calls(self):
        try:
            with open(os.path.join(self.tmp, "calls")) as f:
                return f.read().split()
        except FileNotFoundError:
            return []

    def log(self):
        try:
            with open(os.path.join(self.state, "dispatch-tick.log")) as f:
                return f.read().splitlines()
        except FileNotFoundError:
            return []

    def assertClean(self, p):
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stderr, "", "the tick must not emit errors (e.g. integer expression)")

    def test_no_ready_cards_does_not_dispatch(self):
        p = self.run_tick(FAKE_LIST_OUT="no ready cards\\n")
        self.assertClean(p)
        self.assertEqual(self.calls(), ["list"])
        self.assertEqual(self.log(), [])

    def test_empty_listing_does_not_dispatch(self):
        p = self.run_tick(FAKE_LIST_OUT="")
        self.assertClean(p)
        self.assertEqual(self.calls(), ["list"])

    def test_listing_failure_does_not_dispatch(self):
        p = self.run_tick(FAKE_LIST_OUT="▶ t_1\\n", FAKE_LIST_RC="3")
        self.assertClean(p)
        self.assertEqual(self.calls(), ["list"])
        self.assertEqual(len(self.log()), 1)
        self.assertIn("SKIP ready listing failed rc=3", self.log()[0])

    def test_ready_cards_dispatch_once_and_log_one_line(self):
        p = self.run_tick(FAKE_LIST_OUT="▶ t_1\\n▶ t_2\\n  other\\n")
        self.assertClean(p)
        self.assertEqual(self.calls(), ["list", "dispatch"])
        self.assertEqual(len(self.log()), 1)
        self.assertIn("DISPATCH ready=2 spawned=2 rc=0", self.log()[0])

    def test_lock_fd_not_inherited_by_dispatch(self):
        self.run_tick(FAKE_LIST_OUT="▶ t_1\\n")
        self.assertNotIn("fd9-inherited", self.calls())

    def test_lease_present_at_start_skips_everything(self):
        os.makedirs(self.state)
        with open(os.path.join(self.state, "qualification.lock"), "w") as f:
            f.write("qual-run-6\n")
        p = self.run_tick(FAKE_LIST_OUT="▶ t_1\\n")
        self.assertClean(p)
        self.assertEqual(self.calls(), [])
        self.assertIn("SKIP qualification lease active (qual-run-6)", self.log()[0])

    def test_lease_acquired_during_discovery_blocks_dispatch(self):
        p = self.run_tick(FAKE_LIST_OUT="▶ t_1\\n", FAKE_LEASE_DURING_LIST="1")
        self.assertClean(p)
        self.assertEqual(self.calls(), ["list"])
        self.assertIn("SKIP qualification lease acquired during discovery", self.log()[0])

    def test_overlapping_tick_skips(self):
        os.makedirs(self.state)
        with open(os.path.join(self.state, "dispatch-tick.flock"), "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            p = self.run_tick(FAKE_LIST_OUT="▶ t_1\\n")
        self.assertClean(p)
        self.assertEqual(self.calls(), [])
        self.assertIn("SKIP previous tick still running", self.log()[0])

    def test_lock_released_after_tick(self):
        self.run_tick(FAKE_LIST_OUT="▶ t_1\\n")
        p = self.run_tick(FAKE_LIST_OUT="▶ t_1\\n")
        self.assertClean(p)
        self.assertEqual(self.calls(), ["list", "dispatch", "list", "dispatch"])


if __name__ == "__main__":
    unittest.main()
