#!/usr/bin/env python3
"""After the ladder passes >=96K, verify Hermes admission and one grounded read.

No production profile/config edits. Raw gateway traces stay private. This is
tool grounding and context admission, not engineering task qualification.
"""
import argparse
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import shlex
import signal
import socket
import subprocess
import time
import urllib.request


def scored_chat(alias, content, expected, timeout=120, base_url='http://127.0.0.1:18161'):
    request = urllib.request.Request(
        base_url + '/v1/chat/completions',
        data=json.dumps({
            'model': alias, 'messages': [{'role': 'user', 'content': content}],
            'temperature': 0, 'max_tokens': 128, 'response_format': {'type': 'json_object'},
            'chat_template_kwargs': {'enable_thinking': False},
        }).encode(),
        headers={'Content-Type': 'application/json'},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            choice = json.load(response)['choices'][0]
    except (OSError, ValueError, KeyError, IndexError) as exc:
        return {'status': 'FAIL', 'error': str(exc)}
    raw = choice['message'].get('content', '')
    try:
        actual = json.loads(raw)
    except (ValueError, TypeError):
        actual = raw
    return {
        'status': 'PASS' if actual == expected and choice['finish_reason'] == 'stop' else 'FAIL',
        'actual': actual, 'expected': expected, 'finish_reason': choice['finish_reason'],
    }


def coding_smoke(alias):
    prompt = (
        "Both variables carry integer expert IDs. resident is None when there is no cached expert. "
        "Fix this Python cache dispatch bug:\n"
        "if resident is not None:\n"
        "    execute(resident)\n"
        "else:\n"
        "    execute(load(selected))\n"
        "A resident expert with the wrong ID must never execute in place of the selected expert. "
        "On a miss, load and execute the selected expert. Return only JSON with two keys: "
        "condition, the mismatch expression comparing resident then selected using a Python operator; "
        "and on_miss, the name of the fidelity-preserving action, using load_selected or execute_resident."
    )
    expected = {'on_miss': 'load_selected', 'condition': 'resident != selected'}
    result = scored_chat(alias, prompt, expected)
    actual = result.get('actual')
    if isinstance(actual, dict) and actual.keys() == expected.keys():
        try:
            condition = ast.dump(ast.parse(actual['condition'], mode='eval'))
        except (SyntaxError, TypeError, ValueError):
            return result
        correct = condition == ast.dump(ast.parse(expected['condition'], mode='eval'))
        if correct and actual['on_miss'] == expected['on_miss'] and result['finish_reason'] == 'stop':
            result['status'] = 'PASS'
    return result


def vision_smoke(alias, base_url='http://127.0.0.1:18161'):
    from PIL import Image

    fixture = Image.new('RGB', (128, 128), 'red')
    fixture.paste('blue', (64, 0, 128, 128))
    png = io.BytesIO()
    fixture.save(png, 'PNG')
    image = base64.b64encode(png.getvalue()).decode('ascii')
    content = [
        {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + image}},
        {'type': 'text', 'text': 'Name the colors of the left and right halves. '
                                 'Return only JSON with keys left and right and lowercase color names.'},
    ]
    return scored_chat(alias, content, {'left': 'red', 'right': 'blue'}, timeout=180, base_url=base_url)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--ladder',required=True);ap.add_argument('--output',required=True)
    ap.add_argument('--engineering128',action='store_true',
                    help='run a single 128K coding and grounded-tool smoke using the verified baseline')
    ap.add_argument('--vision-projector', type=Path)
    ap.add_argument('--coding-only', action='store_true', help='retest only the 128K coding case')
    a=ap.parse_args();summary=json.loads(Path(a.ladder).read_text())
    if (a.vision_projector or a.coding_only) and not a.engineering128:
        ap.error('--vision-projector and --coding-only require --engineering128')
    ctx=131072 if a.engineering128 else summary['largest_tested_pass']
    assert ctx and ctx>=98304 and summary['worker_context_pass']
    assert any(row['context_tokens']==ctx and row['status']=='PASS' for row in summary['results'])
    assert summary['config_unchanged']
    try:
        with socket.create_connection(('127.0.0.1',18161),timeout=1):pass
    except OSError:pass
    else:raise RuntimeError('Experimental port occupied; do not overlap tests')
    root=Path('/home/joe/.local/state/tandem-5090fe') / (
        'engineering128-coding' if a.coding_only else
        'engineering128-grounding' if a.engineering128 else 'context-grounding')
    root.mkdir(exist_ok=True,parents=True)
    nonce='CTX-WORKER-'+secrets.token_hex(16);nonce_path=root/'nonce.txt';nonce_path.write_text(nonce+'\n')
    prompt=root/'prompt.txt';prompt.write_text('Use the terminal tool once to execute exactly /usr/bin/cat '+str(nonce_path)+
        '. Then reply with only the file contents. Do not run any other commands, change files, delegate, or use another model.')
    script=Path(__file__).parent/'run_long_context.sh';start=time.monotonic();server_log=root/'engine.log'
    config=Path('/home/joe/.config/llama-swap/config.yaml');before=hashlib.sha256(config.read_bytes()).hexdigest()
    alias='deepseek-v41-flash-tandem-long-context'
    result={'context':ctx,'scope':'Hermes context admission plus native tool grounding; not full engineering accuracy'}
    with server_log.open('w') as log:
        server_args=['bash',str(script),'18161',str(ctx),alias]
        if a.vision_projector:
            server_args.append(str(a.vision_projector))
        server=subprocess.Popen(server_args,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            while True:
                if server.poll() is not None:raise RuntimeError('owned test server exited during startup')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:18161/health',timeout=2) as f:
                        if json.load(f).get('status')=='ok':break
                except OSError:pass
                if time.monotonic()-start>180:raise TimeoutError('startup bound exceeded')
                time.sleep(1)
            with urllib.request.urlopen('http://127.0.0.1:18161/props',timeout=5) as f:props=json.load(f)
            actual_ctx=props['default_generation_settings']['n_ctx'];assert actual_ctx==ctx
            if a.engineering128:
                result['modalities']=props.get('modalities', {})
                result['coding']=coding_smoke(alias)
            if a.coding_only:
                result.update(status=result['coding']['status'], actual_context=actual_ctx,
                              scope='128K coding regression only')
            else:
                if a.vision_projector:
                    result['vision']=vision_smoke(alias) if result['modalities'].get('vision') else {
                        'status': 'FAIL', 'error': 'backend does not advertise vision with the projector'}
                argv=['hermes','chat','--ignore-user-config','--ignore-rules','--provider','custom',
                      '--base-url','http://127.0.0.1:18161/v1','--api-key','local-context-probe',
                      '--model',alias,'--reasoning','low',
                      '--toolsets','terminal','--max-turns','3','--oneshot','--format','stream-json',
                      '--in',str(root),'--query-file',str(prompt)]
                done=subprocess.run(argv,capture_output=True,text=True,timeout=600)
                (root/'events.jsonl').write_text(done.stdout);(root/'stderr.txt').write_text(done.stderr)
                events=[]
                for line in done.stdout.splitlines():
                    try:events.append(json.loads(line))
                    except ValueError:pass
                calls=[x for x in events if x.get('type')=='tool_use' and x.get('name')=='terminal']
                allowed=[]
                for x in calls:
                    try:parts=shlex.split(x.get('input',{}).get('command',''))
                    except ValueError:parts=[]
                    if len(parts)==2 and parts[0] in ['cat','/usr/bin/cat'] and parts[1]==str(nonce_path):allowed.append(x)
                ids={x.get('tool_call_id') for x in allowed};tool_ok=False
                for x in events:
                    if x.get('type')=='tool_result' and x.get('tool_call_id') in ids:
                        try:
                            raw=x.get('output','')
                            value=raw if isinstance(raw,dict) else json.loads(raw)
                        except (ValueError,TypeError):continue
                        tool_ok=value.get('exit_code')==0 and value.get('output','').strip()==nonce
                final=next((x for x in reversed(events) if x.get('type')=='result'),{})
                all_calls=[x for x in events if x.get('type')=='tool_use']
                passed=(done.returncode==0 and final.get('exit_code')==0 and tool_ok
                        and len(calls)==1 and len(all_calls)==1 and final.get('text','').strip()==nonce)
                result.update(status='PASS' if passed and result.get('coding', {}).get('status', 'PASS')=='PASS' else 'FAIL',
                    hermes_tool_status='PASS' if passed else 'FAIL',actual_context=actual_ctx,hermes_exit_code=done.returncode,
                    terminal_calls=len(calls),verified_read=tool_ok,exact_final_nonce=final.get('text','').strip()==nonce,
                    error=final.get('error'),session_id=final.get('session_id'),usage=final.get('tokens'),
                    private_trace_sha256=hashlib.sha256(done.stdout.encode()).hexdigest())
        except Exception as e:result.update(status='FAIL',error=str(e))
        finally:
            if server.poll() is None:
                os.killpg(server.pid,signal.SIGTERM)
                try:server.wait(timeout=30)
                except subprocess.TimeoutExpired:os.killpg(server.pid,signal.SIGKILL);server.wait(timeout=10)
    result['config_unchanged']=hashlib.sha256(config.read_bytes()).hexdigest()==before
    result['elapsed_seconds']=time.monotonic()-start
    Path(a.output).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
    raise SystemExit(0 if result.get('status')=='PASS' and result['config_unchanged'] else 1)


if __name__=='__main__':main()
