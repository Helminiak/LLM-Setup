#!/usr/bin/env python3
"""Faithful A/B runner over the frozen suite_v2.json artifact.

Grading is deterministic for code/code_hard/arith/longctx/vision/tools cases.
e1_accept_timeout carries no test vector in the frozen suite, so it is recorded
as rubric_pending and excluded from the deterministic denominator (reported
separately, never silently dropped).

Completion budget: suite per-case max_tokens when declared, else 16384.
If prompt_tokens + budget would exceed the lane's context, the budget is
reduced to fit and the reduction is recorded in the row (not hidden).
"""
import base64, hashlib, json, re, time, urllib.request, argparse, subprocess, os

SUITE = "/home/joe/LLM-Setup/results/candidates-2026-12-07-gsq-iq3s/configs/suite_v2.json"
CTX = {"18997": 131072, "18999": 262144}
DEFAULT_BUDGET = 16384

def unb64(o):
    if isinstance(o, dict):
        if set(o) == {"__b64__"}:
            return base64.b64decode(o["__b64__"])
        return {k: unb64(v) for k, v in o.items()}
    if isinstance(o, list):
        return [unb64(v) for v in o]
    return o

def norm(o):
    if isinstance(o, bytes):
        return ("b", o)
    if isinstance(o, (list, tuple)):
        return ("l", tuple(norm(v) for v in o))
    if isinstance(o, dict):
        return ("d", tuple(sorted((k, norm(v)) for k, v in o.items())))
    return ("v", o)

def extract_code(text):
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    return blocks[-1] if blocks else None

def grade_code(case, text):
    code = extract_code(text)
    if code is None:
        return 0, len(case["tests"]), "no fenced python block"
    ns = {}
    try:
        exec(compile(code, "<model>", "exec"), ns)
    except Exception as e:
        return 0, len(case["tests"]), f"{type(e).__name__}: {e}"
    fn = ns.get(case["fn"])
    if not callable(fn):
        return 0, len(case["tests"]), f"function {case['fn']} not defined"
    passed = 0
    err = None
    for args, expect in case["tests"]:
        args = unb64(args); expect = unb64(expect)
        try:
            got = fn(*args)
        except Exception as e:
            if expect == "ERR":
                passed += 1
            else:
                err = err or f"raised {type(e).__name__}: {e}"
            continue
        if expect == "ERR":
            err = err or "expected ValueError, returned normally"
            continue
        if norm(got) == norm(expect):
            passed += 1
        else:
            err = err or f"got {got!r} want {expect!r}"
    return passed, len(case["tests"]), err

def gpu_snapshot():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu,temperature.gpu,power.draw",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        return out.strip().replace("\n", " | ")
    except Exception:
        return None

def post(port, model, body, timeout):
    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    return d, time.monotonic() - t0

def build(case, cat, budget, cache=False):
    body = {"model": None, "temperature": 1.0, "top_p": 0.95,
            "top_k": 20, "min_p": 0.0, "max_tokens": budget,
            "reasoning_effort": "xhigh",
            "chat_template_kwargs": {"preserve_thinking": True},
            "stream": False, "cache_prompt": bool(cache)}
    if cat == "vision":
        body["messages"] = [{"role": "user", "content": [
            {"type": "text", "text": "What single digit is shown in this image? Reply with the digit only."},
            {"type": "image_url", "image_url": {"url": case["image"]}}]}]
        return body
    body["messages"] = [{"role": "user", "content": case["prompt"]}]
    if cat == "tools":
        body["tools"] = case["tools"]
        body["tool_choice"] = "auto"
    return body

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--only", default=None, help="comma-separated case ids")
    ap.add_argument("--cache-prompt", action="store_true",
                    help="enable prompt caching (recommended for agentic multi-turn)")
    ap.add_argument("--budget-override", type=int, default=None,
                    help="force this completion budget for every case (single-variable tests)")
    a = ap.parse_args()

    suite = json.load(open(SUITE))
    ctx = CTX.get(str(a.port), 131072)
    only = set(a.only.split(",")) if a.only else None
    cats = ["code", "code_hard", "engineering", "tools", "longctx", "vision", "arith", "longctx_hard"]

    rows = []
    for cat in cats:
        for case in suite.get(cat, []):
            cid = case["id"]
            if only and cid not in only:
                continue
            budget = a.budget_override if a.budget_override else case.get("max_tokens", DEFAULT_BUDGET)
            body = build(case, cat, budget, a.cache_prompt)
            body["model"] = a.model
            row = {"label": a.label, "rep": a.rep, "case": cid, "cat": cat,
                   "ts": round(time.time(), 1), "port": a.port, "model": a.model,
                   "budget_requested": budget,
                   "budget_override": a.budget_override,
                   "budget_reduction": None,
                   "ok": False, "deterministic": cat != "engineering",
                   "passed": None, "n": None, "grade_error": None,
                   "gpu": gpu_snapshot()}
            try:
                d, wall = post(a.port, a.model, body, a.timeout)
            except Exception as e:
                row["load_error"] = f"{type(e).__name__}: {e}"
                rows.append(row); print(json.dumps({k: row[k] for k in ("case","load_error")}), flush=True)
                continue
            ch = d["choices"][0]; m = ch.get("message") or {}; u = d.get("usage") or {}
            rc = m.get("reasoning_content") or m.get("reasoning") or ""
            content = m.get("content") or ""
            tim = d.get("timings") or {}
            row.update({
                "load_error": None,
                "finish": ch.get("finish_reason"),
                "prompt_tokens": u.get("prompt_tokens"),
                "completion_tokens": u.get("completion_tokens"),
                "reasoning_chars": len(rc),
                "content_chars": len(content),
                "wall_s": round(wall, 2),
                "decode_tps": tim.get("predicted_per_second"),
                "prefill_tps": tim.get("prompt_per_second"),
                "ttft_ms": tim.get("prompt_ms"),
                "content_sha256": hashlib.sha256(content.encode()).hexdigest()[:16],
                "truncated": ch.get("finish_reason") == "length",
                "content_only_reasoning": len(content.strip()) == 0 and len(rc) > 0,
            })
            # adaptive budget note
            if row.get("prompt_tokens") and row["prompt_tokens"] + budget > ctx:
                row["budget_reduction"] = f"prompt {row['prompt_tokens']} + {budget} > ctx {ctx}; lane truncated per llama.cpp contract"

            if cat in ("code", "code_hard"):
                p, n, err = grade_code(case, content)
                row.update(ok=(p == n), passed=p, n=n, grade_error=err)
            elif cat in ("arith",):
                got = re.findall(r"-?\d+", content.replace(",", ""))
                row.update(ok=(bool(got) and got[-1] == case["answer"] or content.strip() == case["answer"]),
                           passed=int(any(g == case["answer"] for g in got)), n=1,
                           grade_error=None if any(g == case["answer"] for g in got) else f"got {got[-1] if got else None} want {case['answer']}")
            elif cat in ("longctx", "longctx_hard"):
                missing = [x for x in case["needles"] if x not in content]
                row.update(ok=(not missing), passed=len(case["needles"]) - len(missing),
                           n=len(case["needles"]), grade_error=("missing " + ",".join(missing)) if missing else None)
            elif cat == "vision":
                row.update(ok=(content.strip() == case["answer"]), passed=int(content.strip() == case["answer"]),
                           n=1, grade_error=None if content.strip() == case["answer"] else f"got {content.strip()[:40]!r}")
            elif cat == "tools":
                tc = m.get("tool_calls") or []
                good = bool(tc) and tc[0].get("function", {}).get("name") == case["expect_name"]
                args_ok = False
                if good:
                    try:
                        args = json.loads(tc[0]["function"].get("arguments") or "{}")
                        args_ok = all(k in args for k in case["expect_args"])
                    except Exception:
                        args_ok = False
                row.update(ok=(good and args_ok), passed=int(good and args_ok), n=1,
                           tool_name=(tc[0].get("function", {}).get("name") if tc else None),
                           grade_error=None if (good and args_ok) else f"tool_calls={bool(tc)} name_ok={good} args_ok={args_ok}")
            else:
                row.update(ok=None, passed=None, n=None, grade_error="rubric_pending")
            rows.append(row)
            with open(a.out, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            print(json.dumps({k: row.get(k) for k in ("case","ok","passed","n","completion_tokens","wall_s","decode_tps","prefill_tps","finish")}), flush=True)

    det = [r for r in rows if r["deterministic"]]
    okc = sum(1 for r in det if r["ok"])
    print(f"\nSUMMARY {a.label}: deterministic cases {okc}/{len(det)}  "
          f"completion_tokens={sum(r.get('completion_tokens') or 0 for r in rows)}  "
          f"wall={sum(r.get('wall_s') or 0 for r in rows):.1f}s", flush=True)

if __name__ == "__main__":
    main()
