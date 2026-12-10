#!/usr/bin/env python3
"""Tests for validate_release — the path that decides whether lane work is authorised.

Why this file exists: the pre-existing tests drive the *acknowledgement* record path, not the
owner-authorized release path, so the release checks (acceptance evidence, baseline binding, lane
release mapping) had no coverage at all and could be changed without a failing test. Independent
review (Codex, 2026-12-09) reproduced two such defects in this path.

Each test patches the module globals that describe the ACTIVE baseline, then drives hg.validate().
"""
import datetime
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(os.path.dirname(HERE), "tools", "handover_guard.py")
STAMP = "Mon 2026-12-09 09:47:00 UTC"


def load_guard():
    spec = importlib.util.spec_from_file_location("handover_guard_release_under_test", GUARD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Release(unittest.TestCase):
    def setUp(self):
        self.hg = load_guard()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = self.tmp.name
        self.manifest = os.path.join(d, "manifest.json")
        self.lanes = os.path.join(d, "lanes.json")
        self.directive = os.path.join(d, "directive.md")
        self.acceptance = os.path.join(d, "POSTRUN.json")
        self.marker_path = os.path.join(d, "HANDOVER.json")
        with open(self.manifest, "wb") as f:
            f.write(b'{"manifest_id": "BASE-TEST"}')
        with open(self.lanes, "w") as f:
            json.dump({"lanes": [{"unit": "unit-a.service", "port": 19001},
                                 {"unit": "unit-b.service", "port": 19002}]}, f)
        with open(self.directive, "w") as f:
            f.write("owner directive\n")
        os.chmod(self.directive, 0o600)
        self.binding = {"baseline": "BASE-TEST",
                        "manifest_sha256": hashlib.sha256(open(self.manifest, "rb").read()).hexdigest(),
                        "lanes_sha256": hashlib.sha256(open(self.lanes, "rb").read()).hexdigest()}
        self.mdigest = self.binding["manifest_sha256"]
        self.acc = {
            "record": "postrun_acceptance",
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "verdict": "ACCEPTED", "problems": [],
            "interval": {"requests": 120, "declared": ["2026-12-09T09:47", "13:47"]},
            "baseline_manifest_sha256": self.mdigest,
        }
        self.write_acceptance()
        for name, val in (("MANIFEST", self.manifest), ("LANES", ("unit-a.service", "unit-b.service")),
                          ("EXPECTED_PORTS", (19001, 19002)),
                          ("PORT_TO_UNIT", {19001: "unit-a.service", 19002: "unit-b.service"}),
                          ("BINDING", self.binding)):
            p = mock.patch.object(self.hg, name, val)
            p.start()
            self.addCleanup(p.stop)

    def write_acceptance(self, **over):
        self.acc.update(over)
        with open(self.acceptance, "w") as f:
            json.dump(self.acc, f)
        os.chmod(self.acceptance, 0o600)

    def record(self, **over):
        d = {
            "record": "owner_authorized_release",
            "accepted_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "authorization": {
                "supersedes": "supervisor_signed_handover",
                "owner_directive": "test directive",
                "directive_path": self.directive,
                "directive_sha256": hashlib.sha256(open(self.directive, "rb").read()).hexdigest(),
            },
            "postrun_acceptance": {
                "path": self.acceptance,
                "sha256": hashlib.sha256(open(self.acceptance, "rb").read()).hexdigest(),
            },
            "baseline_manifest_sha256": self.mdigest,
            "baseline_binding": dict(self.binding),
            "lanes_released": [
                {"port": 19001, "unit": "unit-a.service", "verified_gone": True},
                {"port": 19002, "unit": "unit-b.service", "verified_gone": True},
            ],
        }
        d.update(over)
        return d

    def marker(self, d, mode=0o600):
        with open(self.marker_path, "w") as f:
            json.dump(d, f)
        os.chmod(self.marker_path, mode)
        return self.marker_path

    def fake_run(self, argv, **kw):
        out = ""
        if argv and argv[0] == "ss":
            out = "State  Recv-Q Send-Q Local Address:Port\n"
        elif "show" in argv and "--value" in argv:
            out = "0\n"          # `systemctl show -p MainPID --value`, checked before the general case
        elif "show" in argv:
            out = f"LoadState=loaded\nActiveEnterTimestamp={STAMP}\n"
        elif "is-active" in argv:
            out = "inactive\n"
        return mock.Mock(returncode=0, stdout=out, stderr="")

    def check(self, d):
        with mock.patch.object(self.hg.subprocess, "run", self.fake_run):
            return self.hg.validate(self.marker(d), 24.0)

    # ---- the record that should pass ------------------------------------------------
    def test_complete_release_is_authorised(self):
        self.assertEqual(self.check(self.record()), 0)

    # ---- binding ------------------------------------------------------------------
    def test_missing_binding_refused(self):
        d = self.record()
        d.pop("baseline_binding")
        self.assertEqual(self.check(d), 1)

    def test_binding_that_does_not_match_active_baseline_refused(self):
        other = dict(self.binding, lanes_sha256="0" * 64)
        self.assertEqual(self.check(self.record(baseline_binding=other)), 1)

    def test_binding_naming_another_baseline_refused(self):
        other = dict(self.binding, baseline="BASE-OTHER")
        self.assertEqual(self.check(self.record(baseline_binding=other)), 1)

    # ---- lane mapping --------------------------------------------------------------
    def test_port_outside_the_binding_refused(self):
        d = self.record()
        d["lanes_released"] = d["lanes_released"] + [
            {"port": 19297, "unit": "basalt-gpu0.service", "verified_gone": True}]
        self.assertEqual(self.check(d), 1)

    def test_unit_that_contradicts_the_binding_refused(self):
        d = self.record()
        d["lanes_released"][1]["unit"] = "unit-a.service"   # same unit claimed twice
        self.assertEqual(self.check(d), 1)

    def test_missing_lane_entry_refused(self):
        d = self.record()
        d["lanes_released"] = d["lanes_released"][:1]
        self.assertEqual(self.check(d), 1)

    def test_omitted_unit_uses_the_binding_not_position(self):
        d = self.record()
        for lane in d["lanes_released"]:
            lane.pop("unit")
        self.assertEqual(self.check(d), 0)

    # ---- acceptance evidence -------------------------------------------------------
    def test_acceptance_verdict_incomplete_refused(self):
        self.write_acceptance(verdict="INCOMPLETE")
        self.assertEqual(self.check(self.record()), 1)

    def test_acceptance_for_another_baseline_refused(self):
        self.write_acceptance(baseline_manifest_sha256="1" * 64)
        self.assertEqual(self.check(self.record()), 1)

    def test_acceptance_mode_group_writable_refused(self):
        os.chmod(self.acceptance, 0o664)
        self.assertEqual(self.check(self.record()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
