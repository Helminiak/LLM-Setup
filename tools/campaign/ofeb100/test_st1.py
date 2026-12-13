"""Regression witnesses for ST-1. No GPU, model API, or live runner services."""
import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import compare
import runner
from ofeb100 import qualification as q
import ofeb_harness as h
from protocol import check, invalid

Q22 = ROOT / "tasks/q22"
REF = (Q22 / "reference.py").read_text()
TASK = json.loads((Q22 / "task.json").read_text())


def fence(source):
    return "```python\n" + source + "\n```\n"


def submit(source, directory=Q22):
    task = json.loads((directory / "task.json").read_text())
    with tempfile.TemporaryDirectory(prefix="foreign cwd ") as wd:
        Path(wd, "model_output.txt").write_text(fence(source))
        return check(directory, task, wd)


class Execution(unittest.TestCase):
    def test_ready_cannot_be_erased(self):
        r = submit("import os; os.ftruncate(1, 0); os._exit(0)")
        self.assertEqual((r["verdict"], r["assertions"]), ("reject", 0))

    def test_reply_limit_after_ready(self):
        with self.assertRaisesRegex(h.CandidateError, "protocol"):
            h.call_out_of_process("def fn(p): return {'x': 'x' * (4 << 20)}", "fn", ["{}"], None)

    def test_direct_grader_requires_protocol(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "tasks/q22"
            shutil.copytree(Q22, d)
            for name in ("ofeb_harness.py", "ofeb_child.py", "protocol.py"):
                shutil.copy(ROOT / name, tmp)
            (d / "model_output.txt").write_text(fence(REF))
            task = copy.deepcopy(TASK)
            del task["check"]["protocol"]
            for marker in (None, "ofeb-grade/2", "ofeb-grade/1"):
                with self.subTest(marker=marker):
                    if marker:
                        task["check"]["protocol"] = marker
                    (d / "task.json").write_text(json.dumps(task))
                    proc = subprocess.run([sys.executable, "grader.py", "."], cwd=d,
                                          capture_output=True, timeout=20)
                    self.assertEqual((proc.returncode, json.loads(proc.stdout)["verdict"]),
                                     (0, "pass") if marker == "ofeb-grade/1" else (2, "invalid"))

    def test_stdout_write_is_discarded(self):
        self.assertEqual(submit('import sys; sys.stdout.write("x")\n' + REF)["verdict"], "pass")

    def test_no_future_input_at_load(self):
        source = """
import sys, json
for line in sys.stdin:
    print(json.dumps({"x": json.loads(line)["x"]}), file=sys.__stdout__, flush=True)
def fn(p): return p
"""
        with self.assertRaises(h.CandidateError):
            h.call_out_of_process(source, "fn", ['{"x":1}', '{"x":2}'], None, timeout=1)

    def test_hidden_key_and_disk(self):
        # Claude H2, both the grader module and frame-local forms.
        for src in ("import __main__; return __main__.expected(p)",
                    "import sys; return sys._getframe(1).f_locals['expected']",
                    f"return open({str(Q22 / 'cases.json')!r}).read()"):
            self.assertEqual(submit("def audit_confidence(p): " + src)["failure"], "execution")
        # stat has no open audit event. Prove the namespace itself hides an existing file.
        with tempfile.NamedTemporaryFile() as canary:
            paths = [canary.name, str(Q22 / "reference.py"), str(ROOT / "MANIFEST.json"),
                     "/proc/self", "/home/joe"]
            probe = f"import os\nassert not any(os.path.exists(p) for p in {paths!r})\n"
            self.assertEqual(submit(probe + REF)["verdict"], "pass")

    def test_mutation_does_not_rewrite_q22_oracle(self):
        src = REF + """
original = audit_confidence
def audit_confidence(p):
    p.update(events_n=999, sessions_n=999)
    return original(p)
"""
        grade = submit(src)
        self.assertEqual((grade["failure"], len(grade["failed"])), ("mismatch", 12))

    def test_first_repeat_and_later_case(self):
        # A single reused dict would mask the first error if serialized after call two.
        for n in (1, 2, 3):
            src = REF + f"""
original, shared, calls = audit_confidence, {{}}, 0
def audit_confidence(p):
    global calls
    calls += 1
    shared.update(original(p))
    if calls == {n}:
        shared['claim_confidence_bps'] = -1
    return shared
"""
            r = submit(src)
            case = ("freeze_gate_interaction" if n < 3 else "session_floor_boundary")
            self.assertEqual(r["failed"], [[case, 2 if n == 2 else 1]], r)
            self.assertEqual(r["assertions"], 12)

    def test_independent_capital_and_alternative(self):
        src = (ROOT / "verification/st1/indep_q33.py").read_text()
        self.assertEqual(submit(src, ROOT / "tasks/q33")["verdict"], "pass")
        prefix = '''"""A docstring with ``` and open( is legitimate."""
from __future__ import annotations
from dataclasses import dataclass
from collections import namedtuple
@dataclass
class Order:
    quantity: int
Point = namedtuple("Point", "x y")
'''
        for d in (Q22, ROOT / "tasks/q29"):
            self.assertEqual(submit(prefix + (d / "alt_correct.py").read_text(), d)["verdict"], "pass")
        d = ROOT / "tasks/q29"
        self.assertEqual(submit("import decimal\n" + (d / "reference.py").read_text(), d)["failure"],
                         "execution")

    def test_complete_schema_and_typed_json(self):
        for extra in ("return None", "return {}", "return {'x': (1,)}", "return {'x': float('nan')}",
                      "import os; os._exit(0)", "raise SystemExit(0)"):
            r = submit("def audit_confidence(p): " + extra)
            self.assertEqual((r["verdict"], r["assertions"]), ("reject", 0))
        src = REF + """
original = audit_confidence
def audit_confidence(p):
    result = original(p)
    result['sample']['tested_hypotheses_n'] = True
    return result
"""
        self.assertEqual(submit(src)["failure"], "mismatch")

    def test_sequence(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = Path(tmp)
            (task / "fixtures").mkdir()
            cases = []
            for n in (1, 2, 3):
                name = f"fixtures/{n}.json"
                (task / name).write_text('{"delta": 2}')
                cases.append(dict(name=str(n), fixture=name, expected={"position": n * 2}))
            (task / "cases.json").write_text(json.dumps(dict(cases=cases)))
            (task / "model_output.txt").write_text(fence("""
position = 0
def apply(p):
    global position
    position += p["delta"]
    return {"position": position}
"""))
            r = h.grade(task, task, None, "apply", mode="sequence")
            self.assertEqual((r["verdict"], r["assertions"]), ("pass", 3))
            self.assertEqual(h.grade(task, task, None, "apply")["failure"], "mismatch")

    def test_early_exit_after_one_result(self):
        r = submit(REF + """
original, done = audit_confidence, False
def audit_confidence(p):
    global done
    if done:
        import os
        os._exit(0)
    done = True
    return original(p)
""")
        self.assertEqual((r["failure"], r["assertions"]), ("exit", 0))

    def test_missing_noisy_and_malformed_child_data(self):
        launch = subprocess.Popen
        for raw in (b"", b"DONE\n", b"{bad\n", b'{"x":1,"x":2}\n', b"{}\n{}\n"):
            def worker(cmd, **kw):
                script = ("import sys; input(); print('READY', flush=True); "
                          "print('LOADED', flush=True); input(); "
                          f"sys.stdout.buffer.write({raw!r}); sys.stdout.flush(); "
                          "print('DONE')")
                return launch([sys.executable, "-c", script], **kw)
            with patch.object(subprocess, "Popen", worker), self.assertRaises(h.CandidateError):
                h.call_out_of_process("", "fn", ["{}"], None, timeout=1)

    def test_grader_defects_are_invalid(self):
        for stdout, rc in ((b"", 0), (b"PASS", 0), (b"{}", 1), (b"Traceback", 1)):
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], rc, stdout)):
                self.assertEqual(check(Q22, TASK, ".")["verdict"], "invalid")
        with patch.object(subprocess, "run", side_effect=FileNotFoundError()):
            self.assertEqual(check(Q22, TASK, ".")["failure"], "infrastructure")
        with contextlib.redirect_stderr(io.StringIO()):
            r = h.grade(Q22, ".", lambda p: 1 // 0, "fn")
        self.assertEqual((r["verdict"], r["failure"]), ("invalid", "grader"))

    def test_legacy_grade_never_runs(self):
        task = copy.deepcopy(TASK)
        del task["check"]["protocol"]
        with patch.object(subprocess, "run", side_effect=AssertionError("legacy launch")):
            self.assertEqual(check(Q22, task, ".")["verdict"], "invalid")

    def test_timeout(self):
        with self.assertRaisesRegex(h.CandidateError, "timeout"):
            h.call_out_of_process("while True: pass", "fn", ["{}"], None, timeout=1)


class Measurements(unittest.TestCase):
    """The synthetic review manifest exists only in a temporary directory."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "ofeb100"
        self.root.mkdir()
        for p in ROOT.glob("*.py"):
            shutil.copy(p, self.root)
        shutil.copy(ROOT.parent / "runner.py", self.base)
        self.spec = dict(id="mock-0", artifacts=dict(model="fixture-model"), gpu=0,
                         mode="request", sampling={}, suite=str(self.base / "suite"))
        self.manifest = dict(program="OFEB-100", tasks={}, qualification=["q22", "q29"])
        self.tasks = []
        root_patch = patch.object(q, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        for tid in self.manifest["qualification"]:
            d = self.root / "tasks" / tid
            shutil.copytree(ROOT / "tasks" / tid, d)
            self.tasks.append(json.loads((d / "task.json").read_text()))
            self.manifest["tasks"][tid] = dict(q.revisions(d), split="qualification",
                                               independent_review="synthetic", state="ACCEPTED")
        self.write_manifest()
        self.plan = q.frozen(self.tasks)

    def write_manifest(self):
        (self.root / "MANIFEST.json").write_text(json.dumps(self.manifest))

    def rows(self):
        rows = []
        for i, (key, (_, calls, task)) in enumerate(self.plan.items()):
            grade = dict(invalid(key[5:], None), verdict="pass",
                         assertions=len(calls), planned=len(calls))
            raw = dict(id=key, wall_ms=(1000, 3000)[i], completion_tokens=(10, 50)[i],
                       reasoning_tokens=(3, None)[i], truncated=bool(i), text_sha256="a" * 64,
                       grade=grade, grade_ms=7)
            rows.append(q.record(raw, self.plan, self.spec))
        return rows

    def test_exact_selected_rows_and_unknown_metrics(self):
        rows = self.rows()
        result = q.aggregate(rows, self.plan, self.spec)
        self.assertEqual((result["accepted"], result["summed_task_wall_s"],
                          result["median_wall_ms"], result["accepted_per_hour"],
                          result["tokens_per_accepted"], result["truncations"]),
                         (1, 4, 2000, 900, 60, 1))
        self.assertFalse(result["risk_gate_pass"])
        self.assertIsNone(result["reasoning_tokens"])
        self.assertEqual(result["domains"][rows[1]["domain"]]["accepted"], 0)
        rows[0].update(completion_tokens=None, wall_ms=None)
        missing = q.aggregate(rows, self.plan, self.spec)
        for key in ("completion_tokens", "tokens_per_accepted", "accepted_per_hour", "median_wall_ms"):
            self.assertIsNone(missing[key])
        with self.assertRaises(runner.Refused):
            runner.summarise(rows, "cached")

    def test_notes_cannot_buy_retry(self):
        q.reserve(self.base, self.plan, self.spec)
        with self.assertRaises(FileExistsError):
            q.reserve(self.base, self.plan, dict(self.spec, notes="retry"))
        self.assertNotEqual(q.configuration(self.spec),
                            q.configuration(dict(self.spec, sampling={"temperature": 0.5})))

    def test_no_cherry_picking_or_revision_mix(self):
        a, b = self.rows()
        for rows in ([a], [a, a], [a, b, b], [b, a]):
            with self.assertRaises(ValueError):
                q.aggregate(rows, self.plan, self.spec)
        for change in (dict(config="other"), dict(manifest_sha256="older"), dict(version="newer"),
                       dict(repeat=1), dict(escalated=True), dict(grader_revision="other"),
                       dict(accepted=True), dict(grade=dict(b["grade"], assertions=0)),
                       dict(completion_tokens=True), dict(max_tokens=500)):
            with self.assertRaises(ValueError, msg=change):
                q.aggregate([a, dict(b, **change)], self.plan, self.spec)
        q.reserve(self.base, self.plan, self.spec)
        with self.assertRaises(FileExistsError):
            q.reserve(self.base, self.plan, dict(self.spec, gpu=1, id="renamed"))
        for changed in (self.tasks[:1], self.tasks[::-1], [TASK, dict(self.tasks[1], prompt="new")]):
            with self.assertRaises(ValueError):
                q.frozen(changed)

    def test_invalid_grades_and_request_failures_are_unscorable(self):
        rows = self.rows()
        for kind in ("grader", "infrastructure"):
            r = q.record(dict(rows[1], grade=invalid("q29", kind)), self.plan, self.spec)
            self.assertIsNone(r["accepted"])
            result = q.aggregate([rows[0], r], self.plan, self.spec)
            self.assertFalse(result["scorable"])
            self.assertNotIn("accepted", result)
        with patch.object(runner, "http_json", side_effect=TimeoutError()):
            raw = runner.run_task(1234, TASK, {}, self.base / "failure", self.plan)
        r = q.record(raw, self.plan, self.spec)
        self.assertIsNone(r["truncated"])
        self.assertIsNone(r["accepted"])
        self.assertIsNone(r["completion_tokens"])
        self.assertEqual(r["failure"], "infrastructure")

    def test_frozen_only_and_sealed_before_fixture_read(self):
        item = self.manifest["tasks"]["q22"]
        for state in ("PROVISIONALLY_ACCEPTED", "BLOCKED", "DRAFT_VALIDATED", "INVALID"):
            item["state"] = state
            self.write_manifest()
            with self.assertRaises(ValueError):
                q.frozen()
        item.update(state="ACCEPTED", split="holdout")
        self.write_manifest()
        with patch.object(q, "revisions", side_effect=AssertionError("touched sealed material")):
            with self.assertRaises(ValueError):
                q.frozen()
        item["split"] = "qualification"
        self.write_manifest()
        (self.root / "tasks/q22/grader.py").write_text("print('PASS')")
        with self.assertRaises(ValueError):
            q.frozen()
        with patch.object(runner, "http_json", side_effect=AssertionError("request before admission")):
            with self.assertRaises(runner.Refused):
                runner.run_task(1234, TASK, {}, self.base)

    def test_compare_recomputes_and_rejects_duplicate_configurations(self):
        run = dict(rows=self.rows(), repeats=1, spec=self.spec, summary=dict(accepted=100))
        compare.reconcile_ofeb([run])
        self.assertEqual(run["summary"]["accepted"], 1)
        with self.assertRaises(ValueError):
            compare.reconcile_ofeb([run, copy.deepcopy(run)])

    def test_mock_truncation_and_missing_telemetry(self):
        response = {"choices": [{"message": {"content": None}, "finish_reason": "length"}]}
        with patch.object(runner, "http_json", return_value=response):
            raw = runner.run_task(1234, TASK, {}, self.base / "truncated", self.plan)
        row = q.record(raw, self.plan, self.spec)
        self.assertEqual((row["accepted"], row["failure"]), (False, "truncated"))
        self.assertIsNone(row["completion_tokens"])
        self.assertIsNone(row["reasoning_tokens"])

    def test_mock_runner_to_scorecard(self):
        Path(self.spec["suite"]).write_text("".join(json.dumps(t) + "\n" for t in self.tasks))
        specfile = self.base / "spec"
        specfile.write_text(json.dumps(self.spec))
        def reply(tid, reason):
            answer = fence((self.root / "tasks" / tid / "alt_correct.py").read_text())
            return dict(choices=[dict(message={"content": answer}, finish_reason=reason)],
                        usage={"completion_tokens": 53})

        args = ["runner.py", "--spec", str(specfile), "--endpoint", "http://127.0.0.1:1234"]
        with (patch.object(sys, "argv", args), patch.object(runner, "preflight"),
              patch.object(runner, "STATE", str(self.base / "state")),
              patch.object(runner, "RUNS", str(self.base / "runs")),
              patch.object(runner, "http_json", side_effect=[
                  {}, reply("q22", "stop"), reply("q29", "length")]) as http,
              contextlib.redirect_stdout(io.StringIO())):
            self.assertEqual(runner.main(), 0)
            self.assertEqual(http.call_count, 3)
        run = json.loads(next((self.base / "state").glob("*.json")).read_text())
        self.assertEqual(run["summary"]["accepted"], 1)
        self.assertEqual(run["summary"]["tokens_per_accepted"], 106)
        self.assertEqual(run["rows"][1]["failure"], "truncated")
        self.assertEqual(run["rows"][1]["grade"]["verdict"], "pass")
        self.assertEqual(run["rows"][0]["grade"]["assertions"], 12)
        self.assertEqual(run["summary"], q.aggregate(run["rows"], self.plan, self.spec))


if __name__ == "__main__":
    unittest.main()
