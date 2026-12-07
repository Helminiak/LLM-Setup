"""Streaming replay: incomplete-detection over real SSE shapes."""
import sys
sys.path.insert(0,".")
from qwenguard import _scan_stream, _mark
fails=[]
def ck(n,c,d=""):
    print(("PASS  " if c else "FAIL  ")+n+("" if c else " :: "+d))
    if not c: fails.append(n)
LENGTH_SSE=b"""data: {\"choices\":[{\"delta\":{\"content\":\"x\"}}]}\n\ndata: {\"choices\":[{\"finish_reason\":\"length\"}],\"usage\":{\"completion_tokens\":64}}\n\n"""
STOP_SSE=b"""data: {\"choices\":[{\"finish_reason\":\"stop\"}],\"usage\":{\"completion_tokens\":9}}\n\n"""
fr,ct,inc=_scan_stream(LENGTH_SSE)
ck("length_stream_marked_incomplete", fr=="length" and inc is True, f"fr={fr} inc={inc}")
ck("length_stream_token_count", ct==64, f"ct={ct}")
fr2,ct2,inc2=_scan_stream(STOP_SSE)
ck("stop_stream_not_incomplete", fr2=="stop" and inc2 is False, f"fr={fr2} inc={inc2}")
DIE_SSE=b"""data: {\"choices\":[{\"delta\":{\"content\":\"par\"}}]}\n\n"""
fr3,ct3,inc3=_scan_stream(DIE_SSE)
ck("truncated_stream_not_reported_success", fr3 is None and inc3 is None, f"fr={fr3} inc={inc3}")
fr4,_,inc4=_scan_stream(b"")
ck("empty_tail_not_success", fr4 is None and inc4 is None, f"fr={fr4}")
MULTI=b"""data: {\"choices\":[{\"finish_reason\":null}]}\n\ndata: {\"choices\":[{\"finish_reason\":\"length\"}]}\n\ndata: {\"choices\":[{\"finish_reason\":\"stop\"}],\"usage\":{\"completion_tokens\":7}}\n\n"""
f5,c5,i5=_scan_stream(MULTI)
ck("last_finish_reason_wins", f5=="stop" and i5 is False and c5==7, f"fr={f5} ct={c5}")
print()
print("RESULT:", "ALL PASS" if not fails else f"{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
