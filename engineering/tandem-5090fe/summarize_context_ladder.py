#!/usr/bin/env python3
"""Condense completed context receipts; no model calls, no inferred quality PASS."""
import argparse
import hashlib
import gzip
import json
from pathlib import Path


def telemetry(samples):
    combined=[];peaks={};temperatures={}
    for s in samples:
        watts=0;valid=True
        for line in s.get('gpu_csv','').splitlines():
            try:index,util,memory,power,temp,clock=[float(x.strip()) for x in line.split(',')]
            except ValueError:valid=False;continue
            k=str(int(index));watts+=power;peaks[k]=max(peaks.get(k,0),memory)
            temperatures[k]=max(temperatures.get(k,0),temp)
        if valid and s.get('gpu_csv'):combined.append((s['seconds'],watts))
    wh=sum((b[0]-a[0])*(a[1]+b[1])/2 for a,b in zip(combined,combined[1:]))/3600
    return {'gpu_only_energy_wh':wh,'gpu_memory_peak_mib':peaks,
            'gpu_temperature_peak_c':temperatures,'wall_power':'UNAVAILABLE',
            'energy_scope':'GPU-only telemetry for load plus requests; excludes CPU/system energy'}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('directory');ap.add_argument('--output',required=True);a=ap.parse_args()
    root=Path(a.directory);rows=[]
    paths={p.name.removesuffix('.gz'):p for p in root.glob('result-*.json.gz')}
    paths.update({p.name:p for p in root.glob('result-*.json')})
    for name,path in sorted(paths.items(),key=lambda x:int(x[0].split('.')[0].split('-')[-1]),reverse=True):
        raw=gzip.decompress(path.read_bytes()) if path.suffix=='.gz' else path.read_bytes()
        d=json.loads(raw);tests=d.get('tests',[])
        full=next((x for x in tests if x['name']=='near_full_context_engineering_retrieval'),{})
        usage=full.get('response',{}).get('usage',{})
        rows.append({'configured_context':d['context_tokens'],'status':d['status'],
            'actual_prompt_tokens':usage.get('prompt_tokens'),'raw_prompt_tokens':d.get('raw_prompt_tokens'),
            'startup_seconds':d.get('startup_seconds'),'near_full_elapsed_seconds':full.get('elapsed_seconds'),
            'timings':full.get('response',{}).get('timings'),'expected':full.get('expected'),
            'actual':full.get('actual'),'error':d.get('error'),'ubatch':d.get('ubatch'),
            'receipt_sha256':hashlib.sha256(raw).hexdigest(),
            'telemetry':telemetry(d.get('telemetry',[]))})
    highest=max((x['configured_context'] for x in rows if x['status']=='PASS'),default=None)
    doc={'schema_version':1,'contexts':rows,'largest_actual_prompt_pass':highest,
         'worker_minimum':98304,'hermes_compatibility_floor':65536,
         'worker_context_gate':'PASS' if highest and highest>=98304 else 'NOT_QUALIFIED',
         'scope':'Near-full context retrieval and arithmetic; not complete engineering-agent qualification'}
    Path(a.output).write_text(json.dumps(doc,indent=2)+'\n');print(json.dumps(doc,indent=2))


if __name__=='__main__':main()
