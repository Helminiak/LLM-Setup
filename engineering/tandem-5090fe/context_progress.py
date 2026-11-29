#!/usr/bin/env python3
"""Summarize native prefill progress without making inference requests."""
import argparse
import json
from pathlib import Path
import re

p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args();root=Path(a.directory)
summary=root/'summary.json'
completed=set()
if summary.exists():
    d=json.loads(summary.read_text());print('completed',[(x['context_tokens'],x['status']) for x in d['results']])
    completed={x['context_tokens'] for x in d['results']}
for path in sorted(root.glob('engine-*.log')):
    if int(path.stem.split('-')[-1]) in completed:continue
    text=path.read_text(errors='replace')
    sizes=re.findall(r'new prompt, n_ctx_slot = (\d+).*task.n_tokens = (\d+)',text)
    counts=re.findall(r'prompt processing, n_tokens =\s*(\d+).*t =\s*([\d.]+) s / ([\d.]+) tokens per second',text)
    if not sizes:continue
    ctx,total=map(int,sizes[-1]);row={'context':ctx,'prompt_tokens':total}
    if counts:
        n,elapsed,rate=counts[-1];row.update(processed=int(n),prefill_seconds=float(elapsed),average_tokens_per_second=float(rate))
        if len(counts)>1:
            n0,t0,_=counts[-2];delta=float(elapsed)-float(t0)
            if delta>0:
                rate=(int(n)-int(n0))/delta;row['recent_tokens_per_second']=round(rate,2)
                row['projected_remaining_minutes']=round((total-int(n))/rate/60,1) if rate>0 else None
    errors=[x for x in text.splitlines() if any(k in x.lower() for k in ['out of memory','decode() failed','failed to allocate'])]
    if errors:row['last_failure']=errors[-1]
    print(json.dumps(row))
