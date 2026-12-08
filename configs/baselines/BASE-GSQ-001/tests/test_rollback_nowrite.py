"""Dry-run harness: rollback.sh must perform NO write when :18997 ownership is ambiguous or
foreign. Every command that could write (install, mkdir, cp, systemctl, curl) is shimmed on PATH
to log its argv; HOME is an empty temp dir. After each refused run the shim log must contain no
call except read-only ones, and HOME must still be empty. The bash -x trace is kept on failure."""
import os
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "rollback.sh")

SHIM = """#!/bin/bash
echo "$(basename "$0") $*" >> "$SHIM_LOG"
case "$(basename "$0")" in
  ss)
    case "$FAKE_SS" in
      fail)  exit 1 ;;
      nopid) echo 'LISTEN 0 4096 0.0.0.0:18997 0.0.0.0:*' ;;
      multi) echo 'LISTEN 0 4096 127.0.0.1:18997 0.0.0.0:* users:(("llama-server",pid=111,fd=3))'
             echo 'LISTEN 0 4096 [::]:18997 [::]:* users:(("other",pid=222,fd=3))' ;;
      other) echo 'LISTEN 0 4096 0.0.0.0:18997 0.0.0.0:* users:(("llama-server",pid=999,fd=3))' ;;
    esac ;;
  systemctl)
    [ "$2" = show ] && { echo 123; exit 0; }
    exit 0 ;;
esac
exit 0
"""
WRITERS = ("install", "mkdir", "cp", "mv", "ln", "tee", "curl")


class RollbackNoWrite(unittest.TestCase):
    def run_case(self, mode):
        with tempfile.TemporaryDirectory() as tmp:
            bindir, home = os.path.join(tmp, "bin"), os.path.join(tmp, "home")
            os.mkdir(bindir); os.mkdir(home)
            log = os.path.join(tmp, "shim.log")
            open(log, "w").close()
            for name in ("ss", "systemctl") + WRITERS:
                p = os.path.join(bindir, name)
                with open(p, "w") as f:
                    f.write(SHIM)
                os.chmod(p, stat.S_IRWXU)
            env = {"PATH": f"{bindir}:/usr/bin:/bin", "HOME": home, "SHIM_LOG": log, "FAKE_SS": mode}
            r = subprocess.run(["bash", "-x", SCRIPT], env=env, capture_output=True, text=True, timeout=60)
            calls = open(log).read().splitlines()
            ctx = f"mode={mode}\ncalls={calls}\nstderr(trace)=\n{r.stderr}"
            self.assertEqual(r.returncode, 2, ctx)
            self.assertIn("REFUSING", r.stderr, ctx)
            self.assertEqual(os.listdir(home), [], ctx)          # nothing created under HOME
            for c in calls:
                verb = c.split()[0]
                self.assertNotIn(verb, WRITERS, ctx)
                if verb == "systemctl":                           # only `systemctl --user show`
                    self.assertEqual(c.split()[1:3], ["--user", "show"], ctx)
            self.assertNotIn("handover-guard.sh", r.stderr, ctx)  # refused before the guard/write stage
            self.assertNotIn("install -m", r.stderr, ctx)
            self.assertNotIn("daemon-reload", r.stderr, ctx)
            return calls, r.stderr

    def test_ss_failure(self):       self.run_case("fail")
    def test_hidden_pid(self):       self.run_case("nopid")
    def test_multiple_owners(self):  self.run_case("multi")
    def test_foreign_owner(self):    self.run_case("other")


if __name__ == "__main__":
    unittest.main()
