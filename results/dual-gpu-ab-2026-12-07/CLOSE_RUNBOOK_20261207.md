# Interval close runbook — 2026-12-07 19:56 ET

Deterministic sequence to leave the frozen four-hour qualification and enter the
two-lane improvement campaign. Every step has a check; stop on the first failure rather
than proceeding on an assumption.

Frozen interval: **15:56 → 19:56 ET** (lock: `/home/joe/.local/state/qwenguard/qualification.lock`).
The 1.07 h run of 13:06–14:10 is **not** counted. Do not shorten, restart or reconfigure
either lane before 19:56.

---

## 0. Confirm the interval actually completed

```
date; systemctl --user show qwen4-lane-gpu0-nvme.service gsq-iq3s-262144.service \
  -p Id -p ActiveEnterTimestamp -p MemoryCurrent --no-pager
python3 - <<'EOF'
import json
rows=[json.loads(l) for l in open('/home/joe/.local/state/qwenguard/endurance_final.jsonl') if l.strip()]
req=[r for r in rows if r.get('kind')=='req']
print(len(req),'requests', req[0]['ts'], '->', req[-1]['ts'])
print('failed:', sum(1 for r in req if not r.get('ok')))
EOF
```

Gate: first→last span ≥ 4.0 h, both units still `active (running)`, `failed: 0`.
If the span is short, the interval did not complete — do not claim it.

## 1. Grade the interval

```
cd /home/joe/LLM-Setup/results/dual-gpu-ab-2026-12-07
python3 runners/analyse_endurance.py
```

Record: requests per lane/workload, ok/fail, latency distribution, decode and prefill
medians, VRAM peaks, PSS, swap, disk reads, draft acceptance. Paste into
`reports/OWNER_PACKAGE_20261207.md` §13 in place of "running".

## 2. Re-hash the artifacts (only now — this IO perturbs latency)

```
configs/baselines/BASE-GSQ-001/verify.sh 18999 --rehash
```

Gate: all three artifact hashes and the binary hash PASS. This closes **DIV-03**.

## 3. Retire the IQ4_XS lane and restart the guards with the pending fixes

```
systemctl --user stop qwen4-lane-gpu0-nvme.service
systemctl --user restart qwenguard-gpu0 qwenguard-gpu1
sleep 3; for p in 19097 19098; do curl -s -o /dev/null -w "$p %{http_code}\n" http://127.0.0.1:$p/health; done
```

The restart is what puts these into effect (all were prepared earlier today and held back
deliberately so the frozen run stayed frozen):
- metrics lock, Content-Length hardening, `emitted_chars` (pending from the 13:58 checkpoint)
- **DIV-01 fix**: client-declared reasoning budgets are no longer capped at 16384; the
  policy default becomes 24576 (`fix/qg-reasoning-ceiling`)

Gate: both guards 200, and one probe request through :19098 returns
`"action": "pass"` with `reasoning_budget` > 16384 when the request names that budget.

## 4. Dual-GSQ residency smoke test

```
BASE_GSQ_ALIAS=base-gsq-001-gpu0 \
  /home/joe/LLM-Setup/configs/baselines/BASE-GSQ-001/launch.sh 0 18997 262144
```

Use **18997** for the GPU0 copy. GPU1 owns 18999; an earlier draft of this runbook also showed
18999 for GPU0 "if GPU1 is stopped first", which invites a port collision. Do not stop GPU1's
lane to free a port — start the second lane on its own port instead.

Confirm load, then run the smoke test against both guard ports:

```
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:18997/health
python3 runners/dual_gsq_smoke.py --lanes 19097,19098 --rounds 5 --label dual-gsq-001
```

The verifier now resolves each guard's upstream itself, so no manual port mapping is needed.

Gate (all must hold, from the receipt's `checks`):
- 10/10 concurrent requests OK across both lanes
- VRAM ≤ 26,000 MiB per GPU
- `MemAvailable` ≥ 6 GiB throughout
- PSI memory `full avg10` ≤ 10
- swap growth ≤ 2 GiB during the run
- per-lane PSS ≤ 12 GiB
- both lanes healthy afterwards

Also record from `/proc/<pid>/smaps_rollup`: with both lanes mapping the same files,
`Shared_Clean` should rise materially for the second lane and PSS per lane should fall
below its RSS. That is the shared-mapping evidence; a PSS ≈ RSS on both means the
artifacts are being read twice.

**If the gate fails**: do not force it. Run one GSQ lane (GPU1 :18999, the qualified
locus) and give GPU0 a single independent low-footprint experiment, or reduce the
experimental lane's context to 131072 as an explicitly declared separate stratum. Never
report dual-GSQ as proven from one-GPU results.

## 5. Point the GPU0 worker at whatever GPU0 now serves

`qwen4-worker-gpu0` currently declares `qwen4-iq4xs-q8engram-gpu0-qualification`. If GPU0
serves GSQ, update `~/.hermes/profiles/qwen4-worker-gpu0/config.yaml` `default_model` to
`base-gsq-001-gpu0` (keep `base_url http://127.0.0.1:19097/v1`). The alias must match
exactly or requests fail.

## 6. Unlock and dispatch

Only after step 4 passes: `rm /home/joe/.local/state/qwenguard/qualification.lock`.
The dispatch tick then promotes ready cards (see `kanban_dispatch_tick.sh`).

## 7. Report

21:00 ET checkpoint is a reporting milestone, not a stop. Report per experiment: config,
paired control vs candidate, unique tasks vs repetitions, accepted tasks/hour, first-pass
vs corrected, GPU concurrency, review decisions, next queue, baseline/rollback status.
