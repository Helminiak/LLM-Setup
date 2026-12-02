#!/usr/bin/env python3
"""Isolated exact-weight long-context screening: 256K, 128K, 64K, optional 96K.

Never edits llama-swap or terminates a process it did not start. Actual prompts,
not context advertisements, must pass. FP16 KV and original expert bytes remain.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import urllib.error
import urllib.request

from smoke_test import Telemetry

ENGINE=Path('/home/joe/engines/tandem.cpp/v0.5.2-8d077f9fac33-sm120/llama-server')
MODEL=Path('/home/joe/models/tandem/deepseek-v41-flash-iq2-xxs/DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00001-of-00006.gguf')
GUARD=Path('/home/joe/.local/state/inference-research/p7-19-2026-11-11/dashboard/bin/lease_guard.sh')
CONFIG=Path('/home/joe/.config/llama-swap/config.yaml')
BASE='http://127.0.0.1:18161'


def http(path,body=None,timeout=30):
    req=urllib.request.Request(BASE+path,data=None if body is None else json.dumps(body).encode(),
                               headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as f:return json.load(f)


def stopped(p):
    if p.poll() is None:
        os.killpg(p.pid,signal.SIGTERM)
        try:p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            # Exact owned experimental process group, never a shared server.
            os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=10)


def content(text):
    keys={'mixerA':137,'mixerB':251,'mixerC':389,'mixerD':467}
    chunks=[]
    for key,value in keys.items():
        chunks.append(f'\n<engineering-record> component={key}; calibration={value}; units=counts. </engineering-record>\n')
        chunks.append(' x'*text)
    chunks.append('\nRead the four engineering records. Return ONLY JSON with keys total and delta. '
                  'total is the sum of all four calibration counts; delta is mixerD minus mixerA. '
                  'Ignore filler tokens. Do not guess missing values.')
    return ''.join(chunks),{'total':sum(keys.values()),'delta':keys['mixerD']-keys['mixerA']}


def screen(ctx,out,timeout,cache_mib=24576):
    log=out/f'engine-{ctx}.log';start=time.monotonic()
    # Keep context x physical-batch approximately constant. The prior 64K/512
    # failure required ~12GiB extra prefill workspace after auto cache filling.
    # Fixed 12GiB cache/card leaves that workspace; halving context doubles ubatch.
    ubatch=max(32,min(512,(65536*512//ctx)//32*32))
    argv=[str(GUARD),str(ENGINE),'-m',str(MODEL),'--alias',f'tandem-context-{ctx}',
          '--n-gpu-layers','99','--device','CUDA0,CUDA1','--split-mode','layer','--tensor-split','1,1',
          '-cmoe','--moe-cache-mib',str(cache_mib),'--cache-ram','0','--ctx-size',str(ctx),
          '--cache-type-k','f16','--cache-type-v','f16','--parallel','1','--flash-attn','on',
          '--batch-size','512','--ubatch-size',str(ubatch),'--fit','off','--spec-type','none',
          '--jinja','--reasoning','off','--host','127.0.0.1','--port','18161','--no-webui','--verbosity','4']
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='0,1',CUDA_DEVICE_ORDER='PCI_BUS_ID',
             LD_LIBRARY_PATH=str(ENGINE.parent),LLAMA_MOE_TAIL_SKIP='0')
    rec={'context_tokens':ctx,'argv':argv,'ubatch':ubatch,
         'gpu_expert_cache_mib':cache_mib,
         'configuration':'dual GPU, fixed total expert cache, context-scaled ubatch, FP16 KV',
         'status':'RUNNING','tests':[],'log':str(log)}
    telemetry=Telemetry();telemetry.start()
    with log.open('w') as stream:
        p=subprocess.Popen(argv,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        rec['pid']=p.pid
        try:
            while True:
                if p.poll() is not None:raise RuntimeError(f'engine exited during load: {p.returncode}')
                try:
                    if http('/health',timeout=2).get('status')=='ok':break
                except (OSError,urllib.error.HTTPError):pass
                if time.monotonic()-start>180:raise TimeoutError('bounded startup exceeded 180 seconds')
                time.sleep(1)
            rec['startup_seconds']=time.monotonic()-start
            rec['props']=http('/props')
            body={'model':f'tandem-context-{ctx}','messages':[{'role':'user','content':'Return only OK.'}],
                  'temperature':0,'max_tokens':8,'chat_template_kwargs':{'enable_thinking':False}}
            t=time.monotonic();r=http('/v1/chat/completions',body,timeout=90)
            rec['tests'].append({'name':'compute_allocation','elapsed_seconds':time.monotonic()-t,
                                  'response':r,'status':'PASS'})
            # Calibrate raw-token count locally. Leave room for template + 256 output tokens.
            repeat=max(1,(ctx-2048)//4);prompt,expected=content(repeat)
            tokens=http('/tokenize',{'content':prompt,'add_special':True},timeout=60)['tokens']
            goal=ctx-1024
            repeat=max(1,repeat+(goal-len(tokens))//4)
            prompt,expected=content(repeat)
            actual=len(http('/tokenize',{'content':prompt,'add_special':True},timeout=60)['tokens'])
            if not ctx*.95 <= actual <= ctx-512:raise RuntimeError(f'prompt sizing failed: {actual} of {ctx}')
            body['messages'][0]['content']=prompt;body['max_tokens']=256
            rec['prompt_sha256']=hashlib.sha256(prompt.encode()).hexdigest();rec['raw_prompt_tokens']=actual
            rec['expected']=expected
            (out/f'prompt-{ctx}.txt').write_text(prompt)
            t=time.monotonic();r=http('/v1/chat/completions',body,timeout=timeout)
            answer=r['choices'][0]['message'].get('content','').strip()
            try:got=json.loads(answer.strip('`').removeprefix('json').strip())
            except ValueError:got=None
            usage=r.get('usage',{});enough=usage.get('prompt_tokens',0)>=ctx*.95
            rec['tests'].append({'name':'near_full_context_engineering_retrieval','response':r,
                'elapsed_seconds':time.monotonic()-t,'expected':expected,'actual':got,
                'status':'PASS' if got==expected and enough else 'FAIL'})
            rec['status']='PASS' if rec['tests'][-1]['status']=='PASS' else 'FAIL'
        except Exception as e:
            rec['status']='FAIL';rec['error']=str(e)
            if hasattr(e,'read'):rec['error_body']=e.read().decode(errors='replace')[:4000]
        finally:
            stopped(p);telemetry.stop();rec['telemetry']=telemetry.samples
            rec['elapsed_seconds']=time.monotonic()-start;rec['engine_exit_code']=p.returncode
    (out/f'result-{ctx}.json').write_text(json.dumps(rec,indent=2)+'\n')
    print(json.dumps({k:rec.get(k) for k in ['context_tokens','status','error','startup_seconds','elapsed_seconds','raw_prompt_tokens']}),flush=True)
    return {k:v for k,v in rec.items() if k not in ['telemetry','props']}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output-dir',required=True)
    ap.add_argument('--prefill-timeout',type=int,default=3600)
    ap.add_argument('--cache36-replay',action='store_true',
                    help='replay only the validated 256K workload with a 36864 MiB expert cache')
    a=ap.parse_args()
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise RuntimeError('Use a fresh result directory to preserve prior evidence')
    initial=hashlib.sha256(CONFIG.read_bytes()).hexdigest()
    # No concurrent primary model allocation and no existing experimental endpoint.
    with urllib.request.urlopen('http://127.0.0.1:8080/running',timeout=5) as f:
        assert not json.load(f)['running'],'Production model is active; do not unload it automatically'
    try:http('/health',timeout=1)
    except (OSError,urllib.error.HTTPError):pass
    else:raise RuntimeError('Experimental port already in use')
    cache_mib=36864 if a.cache36_replay else 24576
    ladder=[262144] if a.cache36_replay else [262144,131072,65536]
    summary={'schema_version':1,'worker_minimum_tokens':98304,'hermes_floor_tokens':65536,
             'gpu_expert_cache_mib':cache_mib,'ladder':ladder,'results':[],
             'scope':'actual near-full prompt and engineering retrieval; not full agent qualification'}
    for ctx in summary['ladder']:
        summary['results'].append(screen(ctx,out,a.prefill_timeout,cache_mib))
        summary['config_unchanged']=hashlib.sha256(CONFIG.read_bytes()).hexdigest()==initial
        (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    passed={r['context_tokens'] for r in summary['results'] if r['status']=='PASS'}
    if 65536 in passed and 131072 not in passed:
        summary['results'].append(screen(98304,out,a.prefill_timeout))
    summary['config_unchanged']=hashlib.sha256(CONFIG.read_bytes()).hexdigest()==initial
    summary['largest_tested_pass']=max((r['context_tokens'] for r in summary['results'] if r['status']=='PASS'),default=None)
    summary['worker_context_pass']=bool(summary['largest_tested_pass'] and summary['largest_tested_pass']>=98304)
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    assert summary['config_unchanged']
    raise SystemExit(0 if summary['worker_context_pass'] else 1)


if __name__=='__main__':main()
