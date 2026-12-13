"""Parent-owned plan and comparison; candidate exits cannot emit a grade."""
import json
from pathlib import Path
import re
import subprocess
import sys


def main():
    here = Path(__file__).resolve().parent
    report = dict(schema='ofeb-grade/1', task='q06', planned=0, assertions=0,
                  failed=[], verdict='invalid', failure='grader')
    try:
        rows = json.loads((here / 'cases.json').read_text())['cases']
        # Build the entire plan and literal oracle before starting the candidate.
        plan = [(row['name'], call, json.loads((here / row['fixture']).read_text()), row['expected'])
                for row in rows for call in (1, 2)]
        if not plan or len({(p[0], p[1]) for p in plan}) != len(plan):
            raise ValueError('invalid plan')
        report['planned'] = len(plan)
        workdir = Path(sys.argv[1])
        artifact = (workdir / 'model_output.txt').read_text()
        match = re.fullmatch(r'\s*```python[ \t]*\n(.*?)\n```[ \t]*\s*', artifact, re.S)
        if not match or '```' in match[1]:
            report.update(verdict='reject', failure='artifact')
        else:
            request = dict(source=match[1], inputs=[p[2] for p in plan])
            try:
                child = subprocess.run([sys.executable, '-ISB', str(here / 'worker.py')],
                                       input=json.dumps(request), text=True,
                                       capture_output=True, timeout=12)
            except subprocess.TimeoutExpired:
                report.update(verdict='reject', failure='timeout')
            else:
                if child.returncode:
                    report.update(verdict='reject', failure='exit')
                else:
                    try:
                        result = json.loads(child.stdout)
                    except ValueError:
                        result = None
                    if (type(result) is not dict or result.get('completed') is not True
                            or type(result.get('results')) is not list
                            or len(result['results']) != len(plan)):
                        report.update(verdict='reject', failure='protocol')
                    else:
                        # Canonical encodings preserve int/bool/float distinctions.
                        for (name, call, _, expected), actual in zip(plan, result['results']):
                            report['assertions'] += 1
                            passed = json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
                            print('ASSERT %s call %d %s' % (name, call, 'PASS' if passed else 'FAIL'),
                                  file=sys.stderr)
                            if not passed:
                                report['failed'].append([name, call])
                        report.update(verdict='reject' if report['failed'] else 'pass',
                                      failure='mismatch' if report['failed'] else None)
    except (OSError, KeyError, ValueError, TypeError):
        report.update(assertions=0, failed=[], verdict='invalid', failure='grader')
    print(json.dumps(report))
    return {'pass': 0, 'reject': 1, 'invalid': 2}[report['verdict']]


if __name__ == '__main__':
    sys.exit(main())
