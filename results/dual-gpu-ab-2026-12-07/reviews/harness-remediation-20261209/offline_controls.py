"""Supplemental controls only: exercise real graders without claiming HTTP/systemd coverage."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / 'tools/campaign'))
import runner
import selftest_pipeline as pipeline
import selftest_concurrency as concurrency
from selftest_support import Harness

fixture_spec = importlib.util.spec_from_file_location('fake_llama', root / 'tools/campaign/fixtures/fake_llama.py')
fixture = importlib.util.module_from_spec(fixture_spec)
fixture_spec.loader.exec_module(fixture)


def fixture_response():
    handler = object.__new__(fixture.Handler)
    data = json.dumps({'messages': [{'content': 'fixture request'}]}).encode()
    handler.path = '/v1/chat/completions'
    handler.headers = {'Content-Length': str(len(data))}
    handler.rfile = io.BytesIO(data)
    captured = []
    handler.send_json = lambda response, status=200: captured.append(response)
    handler.do_POST()
    return captured[0]


def response_for(text, finish):
    return {'choices': [{'message': {'content': text}, 'finish_reason': finish}],
            'usage': {'completion_tokens': len(text.split())}}


def run(harness):
    tasks = [json.loads(l) for l in (root / 'tools/campaign/suites/eng-core.jsonl').read_text().splitlines()]
    results = {}
    for arm in ('pipeline', 'good', 'bad', 'fixture'):
        rows = []
        for task in tasks:
            if arm == 'fixture':
                response = fixture_response()
            else:
                text, finish = (pipeline.answer_for(task['prompt']) if arm == 'pipeline'
                                else concurrency.answer(task['prompt'], arm == 'good'))
                response = response_for(text, finish)
            workdir = str(harness.runs / arm / task['id'] / 'rep0')
            with patch.object(runner, 'http_json', return_value=response):
                row = runner.run_task(19100, task, {}, workdir=workdir)
            rows.append(row)
        summary = runner.summarise(rows, arm, elapsed_s=3600)
        assert summary['accepted'] == {'pipeline': 2, 'good': 6, 'bad': 0, 'fixture': 0}[arm], summary
        assert summary['infra_invalid'] == summary['unchecked'] == summary['errors'] == 0, summary
        if arm == 'pipeline':
            assert summary['first_pass_rate'] == 0.4 and summary['attempted_acceptance'] == 5, summary
            assert summary['truncated_rate'] == round(1/6, 4) and summary['truncations'] == 1, summary
            assert summary['accepted_per_hour'] == 2, summary
            for row in rows[:2]:
                candidate = Path(row['workdir']) / 'ledger.py'
                assert candidate.read_text().strip() == pipeline.REFERENCE.strip()
                assert 'GRADE: 28/28 (required 28)' in row['check_tail']
        if arm == 'fixture':
            assert summary['reasoning_tokens'] > 0
        print(arm, json.dumps(summary, sort_keys=True))
        results[arm] = {'spec': {'suite': 'eng-core.jsonl'}, 'repeats': 1, 'rows': rows, 'summary': summary}
    # Real comparison CLI on isolated results, including an artifact treatment and unequal repeats.
    base = results['pipeline']
    (harness.state / 'selftest-base.json').write_text(json.dumps(base))
    other = json.loads(json.dumps(base)); other['summary']['arm'] = 'other-artifact'
    other['spec']['artifacts'] = {'model': 'deadbeefdeadbeef'}
    (harness.state / 'selftest-other.json').write_text(json.dumps(other))
    excluded = json.loads(json.dumps(base)); excluded['summary']['arm'] = 'unequal-repeats'; excluded['repeats'] = 2
    (harness.state / 'selftest-excluded.json').write_text(json.dumps(excluded))
    p = subprocess.run([sys.executable, str(root / 'tools/campaign/compare.py'), '--pattern', 'selftest-*.json'],
                       env=harness.env, text=True, capture_output=True, check=True)
    ranked, excluded_text = p.stdout.split('excluded from ranking')
    assert 'pipeline' in ranked and 'other-artifact' in ranked and 'unequal-repeats' not in ranked
    assert 'unequal-repeats' in excluded_text
    print(p.stdout)
    print('SUPPLEMENTAL PASS: real graders, canned responses, populations, fixture protocol and comparison; HTTP/systemd NOT TESTED')

with Harness() as harness:
    run(harness)
