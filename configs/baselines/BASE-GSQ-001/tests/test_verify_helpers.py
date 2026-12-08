"""verify.py: exact dev+inode mapping, documented GPU modes, penalty predicate data source."""
import importlib.util
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("verify", os.path.join(ROOT, "verify.py"))
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
M = json.load(open(os.path.join(ROOT, "manifest.json")))


class Maps(unittest.TestCase):
    MAPS = ("7f00-7f10 r--s 00000000 103:02 12345 /m/a.gguf\n"
            "7f10-7f20 r--p 00001234 103:05 777 /other/fs/file\n"
            "7f20-7f30 rw-p 00000000 00:00 0\n")

    def test_exact_triplet(self):
        ids = v.mapped_ids(self.MAPS)
        self.assertIn((0x103, 2, 12345), ids)
        self.assertNotIn((0x103, 2, 1234), ids)   # substring of inode 12345 and of an offset
        self.assertNotIn((0x103, 2, 777), ids)    # same inode number, different device
        self.assertNotIn((0, 0, 0), ids)          # anonymous mappings ignored


class Modes(unittest.TestCase):
    def test_gpu0_and_gpu1_documented(self):
        modes = {m["port"]: m for m in M["runtime"]["documented_modes"]}
        self.assertEqual(modes[18999]["gpu"], "1")
        self.assertEqual(modes[18997]["gpu"], "0")
        launch = open(os.path.join(ROOT, "launch.sh")).read()
        self.assertIn(f"BASE_GSQ_ALIAS={modes[18997]['alias']} launch.sh 0 18997", launch)


class Penalties(unittest.TestCase):
    def test_build_default_is_data_and_consistent(self):
        pen = M["configuration"]["penalties"]
        self.assertEqual(pen["build_default"]["repeat_penalty"], 1.0)
        self.assertNotIn("this build: 1.00", open(os.path.join(ROOT, "verify.py")).read())
        self.assertNotIn("FAIL on a relaunch", open(os.path.join(ROOT, "verify.py")).read())

    def test_exit_3_documented(self):
        for f in ("verify.py", "verify.sh", "README.md"):
            self.assertRegex(open(os.path.join(ROOT, f)).read(), r"3 EXCEPTION", f)


if __name__ == "__main__":
    unittest.main()
