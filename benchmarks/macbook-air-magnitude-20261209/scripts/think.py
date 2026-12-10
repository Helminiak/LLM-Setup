import json, sys
import bench

base, model, effort = sys.argv[1], sys.argv[2], sys.argv[3]
mt = int(sys.argv[4]) if len(sys.argv) > 4 else 512
bench.REASONING = effort
p = "A farmer has 17 sheep. All but 9 run away. How many remain? Reply with the number and one short sentence."
r = bench.post(base, model, [{"role": "user", "content": p}], mt)
print(json.dumps({"effort": effort, "max_tokens": mt, "text": r["text"][:300], "usage": r["usage"], "wall": round(r["wall"], 2)}))
