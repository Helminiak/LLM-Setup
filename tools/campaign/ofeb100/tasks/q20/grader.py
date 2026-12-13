import ast, json, os, re, subprocess, sys, tempfile
def extract(text):
    m = re.findall(r"^```python\n(.*?)^```[ \t]*$", text, re.M | re.S)
    if len(m) != 1 or text[:text.find("```python")].strip() or text[text.rfind("```")+3:].strip(): raise ValueError("exactly one python fence required")
    ast.parse(m[0]); bad = ("open(", "sock"+"et", "url"+"lib", "request"+"s", "sub"+"process", "os."+"environ", "os."+"getenv", "path"+"lib")
    if any(x in m[0] for x in bad): raise ValueError("forbidden I/O")
    return m[0]
def invoke(code, p):
    with tempfile.TemporaryDirectory(prefix="q20-") as d:
        path = os.path.join(d, "candidate.py")
        with open(path, "w") as f: f.write(code)
        runner = """import importlib.util,json,sys
sp=importlib.util.spec_from_file_location('candidate',sys.argv[1]); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
x=json.load(sys.stdin); print(json.dumps(m.solve(x['events'],x.get('snapshots',[]),x['decision_time_ns'],x['max_position_contracts'],x['risk_budget_cents'],x['tick_value_cents'],x['commission_cents_per_contract_side'],x['slippage_ticks'],x['max_event_age_ns']),sort_keys=True))
"""
        r = subprocess.run([sys.executable,"-c",runner,path], input=json.dumps(p), text=True, capture_output=True, timeout=4)
        if r.returncode: raise RuntimeError(r.stderr[-500:])
        return json.loads(r.stdout)
def main():
    try: code=extract(open("model_output.txt").read()); cases=json.load(open(os.path.join(os.path.dirname(__file__),"cases.json")))["cases"]
    except Exception as e: print("FORMAT FAIL",e); return 1
    ok=True
    for c in cases:
        try:
            got=invoke(code,json.load(open(os.path.join(os.path.dirname(__file__),"fixtures",c["fixture"]))))
            for k,v in c["expected"].items():
                if got.get(k)!=v: raise AssertionError("%s expected %r got %r"%(k,v,got.get(k)))
            print("ASSERT %s PASS"%c["name"])
        except Exception as e: print("ASSERT %s FAIL %s"%(c["name"],e)); ok=False
    return 0 if ok else 1
if __name__=="__main__": sys.exit(main())
