#!/usr/bin/env python3
"""Bounded startup/quant probes and guarded 64MiB CUDA tests; no model load."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def run(argv, env=None, timeout=60):
    start=time.monotonic()
    p=subprocess.run(argv,env=env,text=True,capture_output=True,timeout=timeout)
    return dict(argv=argv,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr,
                elapsed_seconds=time.monotonic()-start)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--output',required=True)
    a=ap.parse_args()
    root=Path('/home/joe/engines/strata-5090fe')
    manifest=json.loads((root/'manifest.json').read_text())
    config=Path.home()/'.config/llama-swap/config.yaml'
    before=hashlib.sha256(config.read_bytes()).hexdigest()
    sys.path.insert(0,'/home/joe/src/llama-gyro/gguf-py')
    from gguf import GGMLQuantizationType as Q
    ts=json.loads((Path(__file__).parent/'evidence/tensors.json').read_text())
    by_name={t['name']:t for t in ts}
    combos=sorted({(by_name[t['name'].replace('down_exps','gate_exps')]['type'],t['type'])
                   for t in ts if t['name'].endswith('ffn_down_exps.weight')})
    receipts=[]
    for b in manifest['binaries']:
        binary=b['path']
        assert hashlib.sha256(Path(binary).read_bytes()).hexdigest()==b['sha256']
        for opt in ['--version','--families','--geometry','--help']:
            receipts.append(run([binary,opt]))
        for gu,down in combos:
            receipts.append(run([binary,'--expert-support',f'{Q[gu].value},{Q[down].value},2560,640']))
    guard=Path('/home/joe/.local/state/inference-research/p7-19-2026-11-11/dashboard/bin/lease_guard.sh')
    device=root/'development-8db8753d5585/strata-device'
    receipts.append(run([str(guard),str(device),'--list-devices'],timeout=120))
    for index in ['0','1']:
        env=dict(os.environ,CUDA_VISIBLE_DEVICES=index)
        rec=run([str(guard),str(device),'--selftest'],env=env,timeout=120)
        rec['physical_gpu_index']=index
        receipts.append(rec)
    after=hashlib.sha256(config.read_bytes()).hexdigest()
    report=dict(schema_version=1,config_before=before,config_after=after,
        config_unchanged=before==after,receipts=receipts,
        api='NOT_TESTED: exact checkpoint refused before serving',
        inference='NOT_TESTED',published_gpu_execution='NOT_TESTED: device tests use development build',
        startup_status='PASS' if all(x['exit_code']==0 for x in receipts) and before==after else 'FAIL')
    Path(a.output).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='receipts'}))
    raise SystemExit(0 if report['startup_status']=='PASS' else 1)


if __name__=='__main__':
    main()
