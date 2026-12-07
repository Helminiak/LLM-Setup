"""Offline tests for llama-swap/insert_basalt_entry.py. No network, no services, temp files only."""
import importlib.util, os, subprocess, sys, tempfile, unittest
from pathlib import Path

import yaml

SCRIPT = Path(__file__).resolve().parent.parent / "llama-swap" / "insert_basalt_entry.py"
spec = importlib.util.spec_from_file_location("insert_basalt_entry", str(SCRIPT))
ins = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ins)

SRC = """healthCheckTimeout: 60
models:
  "cpu-a":
    cmd: "llama-server -m a.gguf --port ${PORT}"
    ttl: 300
  "gpu-b":
    cmd: "llama-server -m b.gguf --port ${PORT}"
    proxy: http://127.0.0.1:${PORT}
groups:
  g1:
    members: ["cpu-a"]
"""


def cli(*args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)


class Installer(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.p = Path(self.d.name)
        self.src = self.p / "src.yaml"
        self.src.write_text(SRC, encoding="utf-8")

    def tearDown(self):
        self.d.cleanup()

    def load(self, path):
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    def test_first_insert(self):
        out = self.p / "out.yaml"
        r = cli(str(self.src), str(out))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("inserted", r.stdout)
        old, new = self.load(self.src), self.load(out)
        self.assertEqual(set(new["models"]), set(old["models"]) | {ins.ALIAS})
        for k in old["models"]:
            self.assertEqual(new["models"][k], old["models"][k])
        self.assertEqual(new["groups"], old["groups"])
        self.assertEqual(new["models"][ins.ALIAS]["ttl"], 0)
        self.assertEqual(self.src.read_text(encoding="utf-8"), SRC)  # source untouched
        self.assertEqual(out.read_text(encoding="utf-8").count('"basalt-deepseek-v41":'), 1)

    def test_repeat_is_identical_noop(self):
        o1, o2 = self.p / "o1.yaml", self.p / "o2.yaml"
        self.assertEqual(cli(str(self.src), str(o1)).returncode, 0)
        r = cli(str(o1), str(o2))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("noop", r.stdout)
        self.assertEqual(o2.read_bytes(), o1.read_bytes())
        self.assertEqual(o2.read_text(encoding="utf-8").count('"basalt-deepseek-v41":'), 1)
        # same SRC -> OUT twice also gives identical bytes
        self.assertEqual(cli(str(self.src), str(o1)).returncode, 0)
        self.assertEqual(o1.read_bytes(), o2.read_bytes())

    def test_conflicting_alias_refused_and_dest_preserved(self):
        conflict = SRC.replace("models:\n", 'models:\n  "basalt-deepseek-v41":\n    cmd: "other"\n', 1)
        self.src.write_text(conflict, encoding="utf-8")
        out = self.p / "out.yaml"
        out.write_text("ORIGINAL\n", encoding="utf-8")
        r = cli(str(self.src), str(out))
        self.assertEqual(r.returncode, 2)
        self.assertIn("different", r.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), "ORIGINAL\n")

    def test_invalid_yaml_refused_and_dest_preserved(self):
        self.src.write_text('models:\n  "a": [unclosed\n', encoding="utf-8")
        out = self.p / "out.yaml"
        out.write_text("ORIGINAL\n", encoding="utf-8")
        r = cli(str(self.src), str(out))
        self.assertEqual(r.returncode, 2)
        self.assertIn("invalid YAML", r.stderr)
        self.assertEqual(out.read_text(encoding="utf-8"), "ORIGINAL\n")

    def test_duplicate_key_in_source_refused(self):
        self.src.write_text(SRC.replace('  "gpu-b":', '  "cpu-a":'), encoding="utf-8")
        out = self.p / "out.yaml"
        r = cli(str(self.src), str(out))
        self.assertEqual(r.returncode, 2)
        self.assertIn("duplicate key", r.stderr)
        self.assertFalse(out.exists())

    def test_missing_models_refused(self):
        self.src.write_text("foo: 1\n", encoding="utf-8")
        out = self.p / "out.yaml"
        self.assertEqual(cli(str(self.src), str(out)).returncode, 2)
        self.assertFalse(out.exists())

    def test_in_place_refused_and_source_unchanged(self):
        r = cli(str(self.src), str(self.src))
        self.assertEqual(r.returncode, 2)
        self.assertIn("in-place", r.stderr)
        self.assertEqual(self.src.read_text(encoding="utf-8"), SRC)

    def test_in_place_via_symlink_refused(self):
        link = self.p / "link.yaml"
        os.symlink(self.src, link)
        r = cli(str(self.src), str(link))
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.src.read_text(encoding="utf-8"), SRC)

    def test_in_place_via_hardlink_refused(self):
        hard = self.p / "hard.yaml"
        os.link(self.src, hard)
        r = cli(str(self.src), str(hard))
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.src.read_text(encoding="utf-8"), SRC)

    def test_two_models_lines_refused(self):
        text = SRC + "notes: |\n  x\nmodels:\n"
        with self.assertRaises(ins.InsertError):
            ins.build(text)

    def test_differently_indented_source_refused(self):
        # Entries indented 4 spaces would be swallowed by the inserted 2-space block.
        four = SRC.replace("\n  ", "\n    ").replace("\n    \"cpu-a\"", "\n    \"cpu-a\"")
        self.assertIsInstance(yaml.safe_load(four)["models"], dict)
        with self.assertRaises(ins.InsertError) as cm:
            ins.build(four)
        self.assertIn("model set changed", str(cm.exception))

    def test_changed_old_definition_detected(self):
        # Full-definition comparison: a candidate whose existing entry differs must be refused,
        # even though the key set is correct.
        real_parse = ins.parse

        def tampering_parse(text, what):
            doc = real_parse(text, what)
            if what == "candidate output":
                doc["models"]["cpu-a"]["ttl"] = 999
            return doc
        ins.parse = tampering_parse
        try:
            with self.assertRaises(ins.InsertError) as cm:
                ins.build(SRC)
            self.assertIn("existing model definitions changed: ['cpu-a']", str(cm.exception))
        finally:
            ins.parse = real_parse

    def test_no_temp_files_left(self):
        out = self.p / "out.yaml"
        cli(str(self.src), str(out))
        self.src.write_text("bad: [\n", encoding="utf-8")
        cli(str(self.src), str(self.p / "x.yaml"))
        self.assertEqual(sorted(f.name for f in self.p.iterdir()), ["out.yaml", "src.yaml"])


if __name__ == "__main__":
    unittest.main()
