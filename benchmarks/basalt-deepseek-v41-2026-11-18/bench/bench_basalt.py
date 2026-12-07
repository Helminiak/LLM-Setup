#!/usr/bin/env python3
"""Frozen-fixture benchmark for basalt-deepseek-v41 through Llama Swap only.

Usage: python3 -I bench_basalt.py LABEL OUTFILE [INTENDED_CONFIG_JSON]
All inference goes to http://127.0.0.1:8080 (Llama Swap). Nothing here talks to the engine directly.

Revision R2 (2026-12-07). The historical results in ../results were produced by the
earlier revision, whose checks were weak substring/key predicates applied to output
truncated to 160 characters. Those results are predicate passes only; see README.
This revision, for future runs:
- stores the full response text, finish_reason, usage and raw timings per run;
- requires finish_reason == "stop" (truncated answers fail);
- checks the exact JSON contract (keys, types and values, no surrounding prose);
- checks the reasoning answer with a LIMITED lexical predicate (first stated clock time
  must be 12:00, no retraction marker anywhere after it, no stray clock times); it is not
  a proof of correctness;
- checks the coding answer STRUCTURALLY ONLY: one extractable code block, exactly one
  top-level merge_intervals definition, allowlisted syntax, and no binding that shadows a
  reserved name (function names, def/lambda parameters, assignment targets). Candidate code is
  NEVER executed and coding behaviour is recorded as UNVERIFIED. Automatic execution of
  model-generated code was removed in R2 because an in-process or child-process runner
  without filesystem/network isolation is not an established security boundary;
- may record the intended config file (sha256 + content). That is the INTENDED config;
  it is not proof of the effective engine configuration.
"""
import ast, datetime, hashlib, json, re, subprocess, sys, time, urllib.request

GATEWAY = "http://127.0.0.1:8080/v1/chat/completions"
MODEL = "basalt-deepseek-v41"
TEMP = 0
HARNESS_REVISION = "R2-2026-12-07"

# ---------------------------------------------------------------- structured JSON

STRUCTURED_EXPECTED = {"name": "nginx", "ports": [80, 443], "enabled": True}
_FENCE = re.compile(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n?```$", re.S)


def _strip_fence(text):
    t = text.strip()
    m = _FENCE.match(t)
    return m.group(1).strip() if m else t


def check_structured(text):
    body = _strip_fence(text)
    try:
        d = json.loads(body)
    except ValueError:
        return False, "not exactly one JSON document (prose or invalid JSON)"
    if not isinstance(d, dict) or set(d) != set(STRUCTURED_EXPECTED):
        return False, "keys must be exactly name, ports, enabled"
    if not isinstance(d["name"], str) or d["name"] != "nginx":
        return False, "name must be the string 'nginx'"
    p = d["ports"]
    if not (isinstance(p, list) and all(type(x) is int for x in p) and sorted(p) == [80, 443] and len(p) == 2):
        return False, "ports must be a list of the ints 80 and 443"
    if d["enabled"] is not True:
        return False, "enabled must be boolean true"
    return True, "exact contract"


# ---------------------------------------------------------------- reasoning

_TIME = re.compile(r"\b(\d{1,2}):(\d{2})(?:\s*([ap])\.?\s*m\.?\b)?|\b(noon|midday|midnight)\b", re.I)
_NEG = re.compile(r"\b(not|never|no|isn't|wasn't|won't|doesn't|cannot|can't|wrong|incorrect|false)\b|n't\b", re.I)
# A retraction of the stated catch-up time, within a bounded window around it.
_RETRACT = re.compile(r"\b(?:is|was)\s+(?:not\s+)?(?:incorrect|wrong|false)"
                      r"|\bnot\s+(?:at\s+)?12:00\b|\bisn't\s+12:00\b|\bno,\s*it\s+isn't\b", re.I)
# Any retraction marker appearing after the stated time (e.g. "12:00. I retract that.",
# "12:00 ... that answer is incorrect", "12:00 is wrong").
_RETRACT_ANY = re.compile(r"\b(?:retract(?:s|ed|ing)?|take\s+(?:that|it)\s+back|mistaken"
                          r"|incorrect|wrong|false|not\s+(?:at\s+)?12:00|isn't\s+12:00)\b", re.I)
_PROMPT_TIMES = {(9, 0), (10, 0)}


def _to_24h(m):
    word = m.group(4)
    if word:
        return (0, 0) if word.lower() == "midnight" else (12, 0)
    h, mi, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").lower()
    if ap == "p" and h != 12:
        h += 12
    elif ap == "a" and h == 12:
        h = 0
    return (h, mi)


def check_reasoning(text):
    """LIMITED lexical answer predicate. It is not a proof of correctness."""
    times = list(_TIME.finditer(text))
    if not times:
        return False, "no clock time stated"
    first = times[0]
    if _to_24h(first) != (12, 0):
        return False, "first stated time is %s, not 12:00" % first.group(0)
    start = max(text.rfind(c, 0, first.start()) for c in ".;!?\n") + 1
    ends = [i for i in (text.find(c, first.end()) for c in ".;!?\n") if i != -1]
    sentence = text[start:min(ends) if ends else len(text)]
    if _NEG.search(sentence):
        return False, "answer sentence negates or disputes 12:00"
    # Any retraction marker anywhere after the stated time. This is deliberately broad:
    # the predicate is a limited lexical screen, not a proof of correctness.
    if _RETRACT.search(text) or _RETRACT_ANY.search(text[first.start():]):
        return False, "answer retracts or disputes 12:00"
    stray = sorted({m.group(0) for m in times[1:] if _to_24h(m) not in _PROMPT_TIMES | {(12, 0)}})
    if stray:
        return False, "other clock times stated: %s" % stray
    return True, "limited predicate: first stated time 12:00, no negation, no stray times"


# ---------------------------------------------------------------- coding (structural only)

_ALLOWED_BUILTINS = ("sorted", "len", "list", "tuple", "max", "min", "range", "enumerate",
                     "abs", "isinstance", "int", "float", "bool", "reversed", "zip", "any", "all",
                     "map", "filter", "set", "dict", "str", "ValueError", "TypeError", "IndexError")
_ALLOWED_NODES = (
    ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Return, ast.Assign, ast.AugAssign,
    ast.AnnAssign, ast.For, ast.While, ast.If, ast.Break, ast.Continue, ast.Pass, ast.Expr,
    ast.Name, ast.Load, ast.Store, ast.Del, ast.Constant, ast.List, ast.Tuple, ast.Dict, ast.Set,
    ast.Subscript, ast.Slice, ast.Attribute, ast.Call, ast.keyword, ast.Lambda, ast.BinOp,
    ast.UnaryOp, ast.BoolOp, ast.Compare, ast.IfExp, ast.ListComp, ast.SetComp, ast.DictComp,
    ast.GeneratorExp, ast.comprehension, ast.Starred, ast.Raise, ast.Assert, ast.Delete,
    ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.expr_context,
)
_ALLOWED_METHODS = {"append", "sort", "extend", "pop", "copy", "insert", "index", "count", "items",
                    "keys", "values", "get"}
_TYPING_NAMES = {"List", "Tuple", "Sequence", "Iterable", "Optional", "Any"}
# Names that must never be introduced as parameters or bindings by a candidate answer.
_DENY_NAMES = {"open", "eval", "exec", "compile", "input", "getattr", "setattr", "delattr",
               "globals", "locals", "vars", "__import__", "breakpoint", "type", "super",
               "object", "memoryview", "help", "exit", "quit"}


def _parse_without_typing_imports(code):
    """Parse code and drop top-level `from typing import <allowlisted names>` (never executed)."""
    tree = ast.parse(code)
    body = []
    for n in tree.body:
        if isinstance(n, ast.ImportFrom) and n.module == "typing" and n.level == 0 and \
                all(a.asname is None and a.name in _TYPING_NAMES for a in n.names):
            continue
        body.append(n)
    tree.body = body
    return tree


def static_check(code):
    """Return None if code is within the allowlist, else a reason string. Never executes code."""
    try:
        tree = _parse_without_typing_imports(code)
    except SyntaxError as e:
        return "syntax error: %s" % e.msg
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "merge_intervals"]
    if len(defs) != 1:
        return "exactly one top-level def merge_intervals required"
    reserved = _ALLOWED_BUILTINS + tuple(_DENY_NAMES)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.Lambda)):
            if isinstance(node, ast.FunctionDef) and (
                    node.name.startswith("_") or node.name in reserved):
                return "function name not allowed: %s" % node.name
            a = node.args
            for arg in a.args + a.kwonlyargs + a.posonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                if arg.arg.startswith("_") or arg.arg in reserved:
                    return "parameter name not allowed: %s" % arg.arg
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            if node.id in reserved or node.id.startswith("__"):
                return "bound name not allowed: %s" % node.id
    for n in tree.body:
        if not isinstance(n, (ast.FunctionDef, ast.Expr)) or (
                isinstance(n, ast.Expr) and not isinstance(n.value, ast.Constant)):
            return "only function definitions and docstrings allowed at top level"
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_NODES):
            return "disallowed syntax: %s" % type(node).__name__
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            return "decorators not allowed"
        if isinstance(node, ast.Attribute):
            if node.attr.startswith("_") or node.attr not in _ALLOWED_METHODS:
                return "attribute not allowed: %s" % node.attr
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return "dunder name not allowed: %s" % node.id
        if isinstance(node, ast.Constant) and isinstance(node.value, (bytes,)):
            return "bytes constants not allowed"
    local = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    local |= {a.arg for n in ast.walk(tree) if isinstance(n, ast.arguments)
              for a in n.args + n.kwonlyargs + n.posonlyargs + [x for x in (n.vararg, n.kwarg) if x]}
    local |= {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            if n.id not in local and n.id not in _ALLOWED_BUILTINS and n.id not in _TYPING_NAMES \
                    and n.id not in ("True", "False", "None"):
                return "name not allowed: %s" % n.id
    return None


def extract_code(text):
    t = text.strip()
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", t, re.S)
    if blocks:
        return blocks[0] if len(blocks) == 1 else None
    return t


def check_coding(text):
    """Structural check only. Candidate code is NEVER executed.

    R2 removed behavioural evaluation of model-generated code: executing it in-process,
    or in a child process without filesystem/network namespace isolation, is not an
    established security boundary. Coding BEHAVIOUR is therefore UNVERIFIED; this
    predicate only reports that an answer is well formed and within the allowlist.
    """
    code = extract_code(text)
    if code is None:
        return False, "multiple code blocks; ambiguous"
    reason = static_check(code)
    if reason:
        return False, "coding structure rejected: " + reason
    return True, ("structural only: single merge_intervals definition, allowlisted syntax; "
                  "coding behaviour UNVERIFIED (code not executed)")


# ---------------------------------------------------------------- fixtures

FIXTURES = [
    {
        "id": "coding",
        "prompt": "Write a Python function merge_intervals(intervals) that merges overlapping closed intervals and returns them sorted. Output only code.",
        # Historical runs used 200 tokens and every coding answer reached that cap; whether it
        # finished by length was not recorded. This revision allows 512 and requires stop.
        "max_tokens": 512,
        "check": check_coding,
    },
    {
        "id": "structured",
        "prompt": 'Return JSON only, no prose: {"name": string, "ports": [int], "enabled": bool} for an nginx summary with ports 80 and 443, enabled true, name "nginx".',
        "max_tokens": 96,
        "check": check_structured,
    },
    {
        "id": "reasoning",
        "prompt": "A train leaves a station at 9:00 going 60 km/h. Another leaves the same station at 10:00 going 90 km/h in the same direction. At what clock time does the second catch the first? Give the time and one line of justification.",
        "max_tokens": 160,
        "check": check_reasoning,
    },
]


def evaluate(fixture, text, finish_reason):
    """Score one answer. A non-'stop' finish fails regardless of content."""
    if finish_reason != "stop":
        return False, "finish_reason=%r (truncated or abnormal)" % finish_reason
    return fixture["check"](text)


# ---------------------------------------------------------------- host probes

def vmstat(keys=("pswpin", "pswpout")):
    out = {}
    for line in open("/proc/vmstat"):
        k, v = line.split()
        if k in keys:
            out[k] = int(v)
    return out


def psi():
    return open("/proc/pressure/memory").read().strip().splitlines()[0]


def gpu():
    r = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used,utilization.gpu",
                        "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return r.stdout.strip().replace("\n", " | ")


def ram_avail_mib():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024


def call(prompt, max_tokens):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "max_tokens": max_tokens, "temperature": TEMP, "stream": False}).encode()
    req = urllib.request.Request(GATEWAY, data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=900) as resp:
        raw = json.loads(resp.read())
    return raw, time.time() - t0


def intended_config(path):
    with open(path, "rb") as fh:
        data = fh.read()
    return {"path": path, "sha256": hashlib.sha256(data).hexdigest(), "content": json.loads(data),
            "note": "intended config file only; not proof of effective engine arguments"}


def run_record(rep, f, raw, wall):
    choice = raw["choices"][0]
    msg = choice.get("message") or {}
    text = msg.get("content") or ""
    finish = choice.get("finish_reason")
    tm = raw.get("timings", {})
    ok, detail = evaluate(f, text, finish)
    return {
        "rep": rep, "fixture": f["id"], "wall_s": round(wall, 2),
        "prompt_tokens": raw["usage"]["prompt_tokens"],
        "completion_tokens": raw["usage"]["completion_tokens"],
        "max_tokens": f["max_tokens"],
        "finish_reason": finish,
        "prefill_tps": tm.get("prompt_per_second"),
        "decode_tps": tm.get("predicted_per_second"),
        "draft_n": tm.get("draft_n"), "draft_accepted_n": tm.get("draft_accepted_n"),
        "correct": ok, "check_detail": detail,
        "response_text": text,
        "reasoning_content": msg.get("reasoning_content"),
        "usage": raw.get("usage"), "timings": tm,
    }


def main():
    label, outfile = sys.argv[1], sys.argv[2]
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    vm0 = vmstat()
    results = {"label": label, "harness_revision": HARNESS_REVISION, "started_utc": started,
               "intended_config": intended_config(sys.argv[3]) if len(sys.argv) > 3 else None,
               "gpu_before": gpu(), "ram_avail_before_mib": ram_avail_mib(), "psi_before": psi(),
               "runs": []}
    for f in FIXTURES:  # warmup, excluded from timing
        call(f["prompt"], 8)
    for rep in range(3):
        for f in FIXTURES:
            raw, wall = call(f["prompt"], f["max_tokens"])
            results["runs"].append(run_record(rep, f, raw, wall))
    vm1 = vmstat()
    results.update({"gpu_after": gpu(), "ram_avail_after_mib": ram_avail_mib(), "psi_after": psi(),
                    "pswpin_delta": vm1["pswpin"] - vm0["pswpin"], "pswpout_delta": vm1["pswpout"] - vm0["pswpout"],
                    "finished_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()})
    with open(outfile, "w") as fh:
        json.dump(results, fh, indent=2)
    dec = [r["decode_tps"] for r in results["runs"] if r["decode_tps"]]
    ok = sum(r["correct"] for r in results["runs"])
    print(f"{label}: runs={len(results['runs'])} correct={ok}/{len(results['runs'])} "
          f"decode_tps_mean={sum(dec)/len(dec):.2f} swap_in={results['pswpin_delta']} swap_out={results['pswpout_delta']}")


if __name__ == "__main__":
    main()
