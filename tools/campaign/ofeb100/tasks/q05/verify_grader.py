"""Regression probes of exit rejection, repeat calls, and artifact envelopes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent


def main():
    reference = (ROOT / 'reference.py').read_text()
    wrapped = reference + '''
original_infer = infer
calls = 0
def infer(case):
    global calls
    calls += 1
    result = original_infer(case)
    if calls % 2 == 0:
        result['reason'] = 'deliberately_wrong_second_call'
    return result
'''
    exits_second = reference + '''
original_infer = infer
calls = 0
def infer(case):
    global calls
    calls += 1
    if calls == 2:
        raise SystemExit(0)
    return original_infer(case)
'''
    sources = {
        'exit_on_import': ('raise SystemExit(0)', 'exit'),
        'exit_on_first_call': ('def infer(case):\n    raise SystemExit(0)', 'exit'),
        'exit_on_second_call': (exits_second, 'exit'),
        'wrong_second_call': (wrapped, 'mismatch'),
        'printed_grade_then_exit': ('print(\'{"verdict":"pass"}\')\nraise SystemExit(0)', 'exit'),
        'no_fence': (None, 'artifact'),
        'extra_fence': (None, 'artifact'),
    }
    start = time.monotonic()
    results = []
    for name, (source, failure) in sources.items():
        with tempfile.TemporaryDirectory(prefix='q05-probe-') as work:
            text = '```python\n' + (source or reference) + '\n```\n'
            if name == 'no_fence':
                text = reference
            if name == 'extra_fence':
                text += '```python\nx = 1\n```\n'
            Path(work, 'model_output.txt').write_text(text)
            proc = subprocess.run([sys.executable, '-ISB', ROOT / 'grader.py', '.'],
                                  cwd=work, capture_output=True, text=True, timeout=15)
            report = json.loads(proc.stdout)
            assert proc.returncode == 1 and report['verdict'] == 'reject', (name, report)
            assert report['failure'] == failure, (name, report)
            if name == 'wrong_second_call':
                expected = [[row['name'], 2] for row in json.loads((ROOT/'cases.json').read_text())['cases']]
                assert report['failed'] == expected, report
            results.append(dict(probe=name, passed=True, failure=report['failure']))
    receipt = dict(probes=results, elapsed_seconds=round(time.monotonic()-start, 6))
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
