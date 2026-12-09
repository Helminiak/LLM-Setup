import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

out = Path('/tmp/campaign-remediation-20261209/results/dual-gpu-ab-2026-12-07/reviews/harness-remediation-20261209')
out.mkdir(parents=True, exist_ok=True)
shutil.copy2('/tmp/campaign-offline-controls-20261209.py', out / 'offline_controls.py')
cwd_other = Path('/tmp/campaign-different-cwd-20261209'); cwd_other.mkdir(exist_ok=True)
cases = [
    ('fresh-origin-main', Path('/tmp/campaign-fresh-20261209'), None),
    ('linked-worktree', Path('/tmp/campaign-linked-20261209'), None),
    ('different-cwd', Path('/home/joe/wt-harness-20261209'), cwd_other),
]
files = subprocess.check_output(['git','diff','--cached','--name-only'], cwd='/tmp/campaign-remediation-20261209', text=True).splitlines()
record = {'base': '38ac57206bdb2f3b7fbdff3cdea5ff134508aa21',
          'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'python': sys.version, 'cases': []}
start = time.monotonic()
for name, root, cwd in cases:
    cwd = cwd or root
    env = {k:v for k,v in os.environ.items() if not k.startswith('CAMPAIGN_')}
    if name == 'different-cwd': env['CAMPAIGN_ROOT'] = str(root)
    case = {'name': name, 'root': str(root), 'cwd': str(cwd), 'tests': [],
            'source_sha256': {p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in files},
            'head': subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()}
    commands = [('provision', [sys.executable,str(root/'tools/campaign/provision_hidden.py')]),
                ('authenticate', [sys.executable,str(root/'tools/campaign/provision_hidden.py'),'--check'])]
    commands.extend((test,[sys.executable,str(root/'tools/campaign'/f'{test}.py')]) for test in
                    ('selftest_grading','selftest_checks','selftest_pipeline','selftest_concurrency','selftest_lifecycle'))
    commands.append(('supplemental-offline', [sys.executable,str(out/'offline_controls.py'),str(root)]))
    for test,cmd in commands:
        t=time.monotonic()
        p=subprocess.run(cmd,cwd=cwd,env=env,text=True,capture_output=True,timeout=120)
        log=out/f'{name}-{test}.log'
        log.write_text('$ '+ ' '.join(cmd)+'\nCWD: '+str(cwd)+'\n'+p.stdout+p.stderr)
        status = 'PASS' if p.returncode == 0 else ('BLOCKED' if 'Operation not permitted' in p.stdout+p.stderr else 'FAIL')
        case['tests'].append({'test':test,'command':cmd,'rc':p.returncode,'status':status,
                              'elapsed_s':round(time.monotonic()-t,3), 'log':log.name,
                              'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()})
        print(name, test, status, 'rc='+str(p.returncode), flush=True)
    record['cases'].append(case)
record['elapsed_s']=round(time.monotonic()-start,3)
assert all(c['source_sha256'] == record['cases'][0]['source_sha256'] for c in record['cases'])
(out/'matrix.json').write_text(json.dumps(record,indent=2)+'\n')
print('matrix elapsed_s='+str(record['elapsed_s']))
