"""Bisect the rejected payload to find what actually breaks tokenisation.

Each variant is sent straight to :18997. Sanitised escaping is applied first so we test the
content, not the special-token issue we already understand.
"""
import copy
import json
import urllib.error
import urllib.request

import qwenguard as q

BASE = json.load(open('/tmp/qg_fail.json'))
BASE['max_tokens'] = 256


def send(payload, label):
    req = urllib.request.Request(
        'http://127.0.0.1:18997/v1/chat/completions',
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            json.load(r)
            print(f"{label:46} 200 OK")
            return 200
    except urllib.error.HTTPError as e:
        print(f"{label:46} {e.code} {e.read()[:90]!r}")
        return e.code
    except Exception as e:
        print(f"{label:46} ERR {type(e).__name__}: {e}")
        return None


def clean(p):
    p = copy.deepcopy(p)
    p, _ = q.sanitise_special_tokens(p)
    return p


send(clean(BASE), 'sanitised, full payload')

# drop the huge tool result
v = clean(BASE)
v['messages'] = [m for i, m in enumerate(v['messages']) if i != 6]
send(v, 'sanitised, message[6] removed')

# truncate it instead of dropping
v = clean(BASE)
v['messages'][6]['content'] = v['messages'][6]['content'][:500]
send(v, 'sanitised, message[6] truncated to 500 chars')

# drop the tools array (20 schemas) but keep all messages
v = clean(BASE)
v.pop('tools', None)
send(v, 'sanitised, tools removed')

# drop stream_options
v = clean(BASE)
v.pop('stream_options', None)
send(v, 'sanitised, stream_options removed')

# replace the tool result with plain filler of the same length
v = clean(BASE)
v['messages'][6]['content'] = 'x' * len(v['messages'][6]['content'])
send(v, 'sanitised, message[6] replaced with filler')

# assistant message with empty content + tool_calls
v = clean(BASE)
if not v['messages'][2].get('content'):
    v['messages'][2]['content'] = 'working'
send(v, 'assistant empty content filled')
