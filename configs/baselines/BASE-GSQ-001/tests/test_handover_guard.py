"""Rejection paths of tools/handover_guard.py. Hermetic: no real marker, manifest, systemctl or
ss is consulted (MANIFEST and subprocess.run are patched per test)."""
import datetime
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("handover_guard",
                                              os.path.join(ROOT, "tools", "handover_guard.py"))
hg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hg)

STAMP = "Mon 2026-12-07 15:00:00 EST"


def fake_systemctl(load="loaded", stamp=STAMP, rc=0):
    def run(cmd, **kw):
        assert cmd[:3] == ["systemctl", "--user", "show"], cmd
        return subprocess.CompletedProcess(cmd, rc, f"LoadState={load}\nActiveEnterTimestamp={stamp}\n", "")
    return run


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.manifest = os.path.join(self.tmp.name, "manifest.json")
        with open(self.manifest, "wb") as f:
            f.write(b'{"x": 1}')
        p = mock.patch.object(hg, "MANIFEST", self.manifest)
        p.start(); self.addCleanup(p.stop)
        self.binding = {"baseline": "BASE-TEST",
                        "manifest_sha256": hashlib.sha256(open(self.manifest, "rb").read()).hexdigest(),
                        "lanes_sha256": "0" * 64}
        p = mock.patch.object(hg, "BINDING", self.binding)
        p.start(); self.addCleanup(p.stop)

    def record(self, **over):
        d = {k: True for k in hg.APPROVALS}
        d.update({
            "acknowledged_by": "supervisor-a",
            "acknowledged_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "evidence": {k: f"evidence/{k}" for k in hg.APPROVALS},
            "baseline_manifest_sha256": hashlib.sha256(open(self.manifest, "rb").read()).hexdigest(),
            "baseline_binding": dict(self.binding),
            "lanes": {u: {"active_enter": STAMP} for u in hg.LANES},
        })
        d.update(over)
        return d

    def marker(self, d, mode=0o600):
        p = os.path.join(self.tmp.name, "HANDOVER.json")
        with open(p, "w") as f:
            json.dump(d, f)
        os.chmod(p, mode)
        return p

    def check(self, d, run=None, max_age=24.0):
        with mock.patch.object(hg.subprocess, "run", run or fake_systemctl()):
            return hg.validate(self.marker(d), max_age)


class MaxAge(Base):
    def test_rejects_non_finite_and_out_of_range(self):
        for v in ("nan", "NaN", "inf", "-inf", "0", "-1", "72.0001", "1e9", "abc", ""):
            val, err = hg.parse_max_age(v)
            self.assertIsNone(val, v)
            self.assertTrue(err, v)

    def test_accepts_bounded_values(self):
        for v, want in (("24", 24.0), ("0.5", 0.5), ("72", 72.0)):
            self.assertEqual(hg.parse_max_age(v), (want, None))

    def test_main_returns_usage_error_for_nan(self):
        m = self.marker(self.record())
        for v in ("nan", "inf", "1e9"):
            self.assertEqual(hg.main(["check", "--marker", m, "--max-age-h", v]), 2, v)

    def test_nan_no_longer_disables_freshness(self):
        # positive control: a 48 h old record is refused at the default 24 h limit
        old = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=48)).isoformat()
        self.assertEqual(self.check(self.record(acknowledged_at=old)), 1)


class UnitBinding(Base):
    def test_valid_record_passes_control(self):
        self.assertEqual(self.check(self.record()), 0)

    def test_missing_unit_fails_closed(self):
        self.assertEqual(self.check(self.record(), fake_systemctl(load="not-found", stamp="")), 1)

    def test_loaded_but_never_active_fails_closed(self):
        self.assertEqual(self.check(self.record(), fake_systemctl(stamp="")), 1)

    def test_systemctl_failure_fails_closed(self):
        self.assertEqual(self.check(self.record(), fake_systemctl(rc=1)), 1)

    def test_systemctl_exception_fails_closed(self):
        def boom(cmd, **kw):
            raise OSError("no systemctl")
        self.assertEqual(self.check(self.record(), boom), 1)

    def test_restarted_lane_refused(self):
        self.assertEqual(self.check(self.record(), fake_systemctl(stamp="Tue 2026-12-08 01:00:00 EST")), 1)

    def test_missing_lane_claim_refused(self):
        self.assertEqual(self.check(self.record(lanes={})), 1)


class RecordShape(Base):
    def test_truthy_non_true_approvals_refused(self):
        for bad in ("true", 1, [True], "false"):
            self.assertEqual(self.check(self.record(**{hg.APPROVALS[0]: bad})), 1, bad)

    def test_wrong_baseline_digest_refused(self):
        self.assertEqual(self.check(self.record(baseline_manifest_sha256="0" * 64)), 1)

    def test_future_timestamp_refused(self):
        fut = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)).isoformat()
        self.assertEqual(self.check(self.record(acknowledged_at=fut)), 1)

    def test_group_writable_marker_refused(self):
        with mock.patch.object(hg.subprocess, "run", fake_systemctl()):
            self.assertEqual(hg.validate(self.marker(self.record(), 0o620), 24.0), 1)

    def test_symlinked_marker_refused(self):
        real = self.marker(self.record())
        link = os.path.join(self.tmp.name, "link.json")
        os.symlink(real, link)
        with mock.patch.object(hg.subprocess, "run", fake_systemctl()):
            self.assertEqual(hg.validate(link, 24.0), 1)

    def test_missing_marker_and_subcommand(self):
        self.assertEqual(hg.validate(os.path.join(self.tmp.name, "absent"), 24.0), 1)
        self.assertEqual(hg.main([]), 2)
        self.assertEqual(hg.main(["check", "--bogus"]), 2)


class BindingOnAcknowledgement(Base):
    """The acknowledgement path must be bound too: trimming lanes.json used to authorise it."""

    def test_missing_binding_refused(self):
        d = self.record()
        d.pop("baseline_binding")
        self.assertEqual(self.check(d), 1)

    def test_wrong_lanes_digest_refused(self):
        d = self.record()
        d["baseline_binding"] = dict(self.binding, lanes_sha256="1" * 64)
        self.assertEqual(self.check(d), 1)

    def test_subset_of_lanes_refused(self):
        d = self.record()
        keep = list(hg.LANES)[0]
        d["lanes"] = {keep: {"active_enter": STAMP}}
        self.assertEqual(self.check(d), 1)


class NamesAgree(unittest.TestCase):
    def test_launch_unit_is_a_guarded_lane(self):
        # Read the ACTIVE baseline's harness, not this directory's: after an activation the
        # gate must name a unit in the lane map the guard actually authorises, and pinning
        # BASE-GSQ-001's script here would silently pass while the live lane went unchecked.
        _name, active_dir, _m, _units, _ports = hg.resolve_baseline()
        gate = open(os.path.join(active_dir, "tools", "lane_gate.sh")).read()
        unit = re.search(r"^GATE_GSQ_UNIT=(\S+)$", gate, re.M).group(1)
        self.assertIn(unit + ".service", hg.LANES)
        launch = open(os.path.join(active_dir, "launch.sh")).read()
        self.assertIn('UNIT="$GATE_GSQ_UNIT"', launch)
        self.assertIn("guard_check", launch)


if __name__ == "__main__":
    unittest.main()
