import json, sys, time
import bench

base, model, secs, pid = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
bench.REASONING = "none"
a = type("A", (), {"sustained": secs, "pid": pid, "base": base, "model": model})
res = {"sustained": [], "started": time.time()}
bench.sustained(a, res)
print(json.dumps(res["sustained"]))
