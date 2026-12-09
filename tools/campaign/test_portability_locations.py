#!/usr/bin/env python3
"""Pins the location contract that the first #75 pass left broken.

Codex's review of 47822ad found that basalt_arm.py resolved its own workspace root and ignored both
CAMPAIGN_RUNS and TMPDIR. A bounded test proved it. These tests fail against that commit and pass against
the one that routes every runner through paths.py.
"""
import importlib
import os
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def fresh_paths(**env):
    saved = {k: os.environ.get(k) for k in ("CAMPAIGN_ROOT", "CAMPAIGN_RUNS", "CAMPAIGN_WORKDIR", "TMPDIR")}
    for k in saved:
        os.environ.pop(k, None)
    os.environ.update({k: v for k, v in env.items() if v is not None})
    try:
        tempfile.tempdir = None          # tempfile caches gettempdir(); without this TMPDIR is ignored
        import paths
        return importlib.reload(paths)
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


class LocationContract(unittest.TestCase):
    def test_runs_honours_campaign_runs(self):
        with tempfile.TemporaryDirectory() as d:
            p = fresh_paths(CAMPAIGN_RUNS=d)
            self.assertEqual(os.path.realpath(p.RUNS), os.path.realpath(d))

    def test_runs_honours_tmpdir_when_campaign_runs_is_unset(self):
        with tempfile.TemporaryDirectory() as d:
            p = fresh_paths(TMPDIR=d)
            self.assertEqual(os.path.realpath(p.RUNS),
                             os.path.realpath(os.path.join(d, "campaign", "runs")))

    def test_root_defaults_to_the_checkout(self):
        p = fresh_paths()
        self.assertEqual(os.path.realpath(p.ROOT), os.path.realpath(str(HERE.parents[1])))

    def test_no_runner_hardcodes_a_tmp_workspace(self):
        offenders = []
        for name in ("basalt_arm.py", "bench_arm.py", "mem_arm.py", "endurance.py"):
            f = HERE / name
            if not f.exists():
                continue
            src = f.read_text()
            if '"/tmp"' in src or "'/tmp'" in src:
                offenders.append(name)
        self.assertEqual(offenders, [], f"these still default to a literal /tmp workspace: {offenders}")

    def test_basalt_arm_uses_the_shared_runner_root(self):
        src = (HERE / "basalt_arm.py").read_text()
        self.assertIn("import paths", src)
        self.assertIn("paths.RUNS", src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
