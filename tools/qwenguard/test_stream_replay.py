"""Streaming replay: incomplete-detection over real SSE shapes."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qwenguard import _scan_stream, _mark
fails = []


def ck(n, c, d=""):
    print(("PASS  " if c else "FAIL  ") + n + ("" if c else " :: " + d))
    if not c:
        fails.append(n)


def run_checks():
    """Run every replay check; returns the list of failed check names."""
    del fails[:]
    LENGTH_SSE=b"""data: {\"choices\":[{\"delta\":{\"content\":\"x\"}}]}\n\ndata: {\"choices\":[{\"finish_reason\":\"length\"}],\"usage\":{\"completion_tokens\":64}}\n\n"""
    STOP_SSE=b"""data: {\"choices\":[{\"finish_reason\":\"stop\"}],\"usage\":{\"completion_tokens\":9}}\n\n"""
    fr, ct, inc, why, _c = _scan_stream(LENGTH_SSE, content_chars=1)
    ck("length_stream_marked_incomplete", fr=="length" and inc is True, f"fr={fr} inc={inc}")
    ck("length_stream_token_count", ct==64, f"ct={ct}")
    fr2, ct2, inc2, why2, _c = _scan_stream(STOP_SSE, content_chars=12)
    ck("stop_stream_not_incomplete", fr2=="stop" and inc2 is False, f"fr={fr2} inc={inc2}")
    DIE_SSE=b"""data: {\"choices\":[{\"delta\":{\"content\":\"par\"}}]}\n\n"""
    fr3, ct3, inc3, why3, _c = _scan_stream(DIE_SSE, content_chars=3)
    ck("truncated_stream_not_reported_success", fr3 is None and inc3 is None, f"fr={fr3} inc={inc3}")
    fr4, _, inc4, _why4, _c = _scan_stream(b"", content_chars=0)
    ck("empty_tail_not_success", fr4 is None and inc4 is None, f"fr={fr4}")
    MULTI=b"""data: {\"choices\":[{\"finish_reason\":null}]}\n\ndata: {\"choices\":[{\"finish_reason\":\"length\"}]}\n\ndata: {\"choices\":[{\"finish_reason\":\"stop\"}],\"usage\":{\"completion_tokens\":7}}\n\n"""
    f5,c5,i5,why5,_c=_scan_stream(MULTI, content_chars=7)
    ck("later_stop_does_not_overwrite_length", f5=="length" and i5 is True and c5==7, f"fr={f5} ct={c5}")

    # A stream that ends with stop but emitted nothing is NOT success (see test_incomplete_detection).
    EMPTY_SSE=b"""data: {\"choices\":[{\"finish_reason\":\"stop\"}],\"usage\":{\"completion_tokens\":0}}\n\n"""
    f6,c6,i6,w6,_c=_scan_stream(EMPTY_SSE, content_chars=0)
    ck("empty_stop_stream_marked_incomplete", i6 is True and w6=="empty_final_content", f"i={i6} why={w6}")
    ck("length_reason_carried", why=="finish_reason=length", f"why={why}")
    return list(fails)


class TestStreamReplay(unittest.TestCase):
    def test_all_replay_checks_pass(self):
        failed = run_checks()
        self.assertEqual(failed, [], f"failed checks: {failed}")


if __name__ == "__main__":
    failed = run_checks()
    print()
    print("RESULT:", "ALL PASS" if not failed else f"{len(failed)} failure(s)")
    sys.exit(1 if failed else 0)
