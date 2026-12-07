"""Replay the exact payload that upstream rejected with HTTP 400.

Control: POST it straight to :18997 -> expect 400 (reproduces the defect).
Fix:     POST it to the guard on :19097 -> expect 200 (guard neutralises the media markers
         and special-token strings that made llama.cpp treat text as an image reference).

max_tokens is set to 2048 and stream disabled so the response is plain JSON: the guard refuses
any allocation with answer_space < 512, and 512 was too small to leave a usable reply.
"""
import json
import urllib.error
import urllib.request

payload = json.load(open('/tmp/qg_fail.json'))
payload['max_tokens'] = 2048
payload['stream'] = False
payload.pop('stream_options', None)


def post(url, label):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=420) as r:
            d = json.load(r)
            ch = (d.get('choices') or [{}])[0]
            u = d.get('usage') or {}
            print(f"{label}: http=200 finish={ch.get('finish_reason')} "
                  f"prompt_tokens={u.get('prompt_tokens')} "
                  f"completion_tokens={u.get('completion_tokens')}")
            return 200
    except urllib.error.HTTPError as e:
        print(f"{label}: http={e.code} {e.read()[:180]!r}")
        return e.code
    except Exception as e:
        print(f"{label}: ERROR {type(e).__name__}: {e}")
        return None


direct = post('http://127.0.0.1:18997/v1/chat/completions', 'direct :18997 (control)')
via_guard = post('http://127.0.0.1:19097/v1/chat/completions', 'guard  :19097 (fix)    ')
print()
print('VERDICT:', 'FIX CONFIRMED' if direct == 400 and via_guard == 200
      else f'direct={direct} guard={via_guard} -> not the expected 400/200 pair')
