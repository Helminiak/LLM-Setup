# Model A SATA → NVMe migration, 2026-12-07

Copy-first migration, hashes verified, SATA originals retained for rollback.

## Why

Model A's artifacts lived on `/dev/sda1` (`/mnt/llm`), a SATA SSD at **90 % full (389 G used,
46 G free)**. The NVMe root has more headroom. Restart latency and cold-page behaviour were the
things to measure, not just "move the files".

## What moved

Only the three files the lane actually loads — 43.18 GB total, not the whole candidate directory:

| file | bytes | sha256 | verified |
|---|---|---|---|
| `Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf` | 20,516,282,464 | `513d029c8c267ee07c9d6742dd9958629bb73d4046604524ce3a6734b813120c` | **MATCH** |
| `Qwen4-35B-A3B-UD-Q8_K_XL-00002-of-00002.gguf` (engram) | 21,760,487,616 | `537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e` | **MATCH** |
| `mmproj-F16.gguf` | 902,822,048 | `3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6` | **MATCH** |

All three hashes were recomputed against the SATA sources after the copy, not taken on trust.

Deliberately **not** copied: `Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002.gguf` (40.53 GB). It is not
loaded by this lane — only shard 2 is used as the `--ple` engram — so moving it would have wasted
40 GB and muddied the comparison. It remains on SATA, where it is dead weight worth reclaiming later
if rollback is ever retired.

## Restart latency — the real effect

Time from `systemctl start` to `health=200`, three rounds, alternating lanes:

| round | SATA | NVMe |
|---|---|---|
| 1 | 58.1 s | 13.0 s |
| 2 | 55.5 s | 17.6 s |
| 3 | 56.1 s | 16.3 s |
| **mean** | **56.6 s** | **15.6 s** |

**3.6× faster restarts**, about 41 seconds saved per cold start. Identical binary, identical
parameters; only the model paths differ.

## Steady-state inference — unchanged

A prefill-heavy request (1,650 prompt tokens, 8 completion tokens, greedy) issued immediately after
a fresh start, so pages are cold:

| round | SATA | NVMe |
|---|---|---|
| 1 | 0.96 s | 1.27 s |
| 2 | 0.87 s | 0.89 s |

Noise, not a difference. That is expected and worth stating plainly: with `--load-mode mmap
--lazy-mode on` only the pages actually touched are faulted in, and once the lane is warm the
storage never comes into it. **The migration buys recovery speed and operational headroom, not
throughput.** Anyone expecting a tokens-per-second improvement from faster storage would be
disappointed.

## State after migration

- `qwen4-lane-gpu0-nvme.service` is the live GPU0 lane, alias unchanged
  (`qwen4-iq4xs-q8engram-gpu0-qualification`), same port, same parameters.
- `qwen4-lane-gpu0.service` (SATA) is retained, stopped, as the rollback unit. Starting it restores
  the pre-migration configuration exactly.
- SATA originals are untouched. `/mnt/llm` still holds all three files plus the unused 40.53 GB
  shard.
- NVMe free space after the copy: ~118 GB.

Rollback: `systemctl --user stop qwen4-lane-gpu0-nvme && systemctl --user start qwen4-lane-gpu0`

## Not done

- No cold-cache comparison with the page cache dropped (`/proc/sys/vm/drop_caches` needs root).
  The "cold" here means cold relative to a fresh process, with the page cache in whatever state the
  preceding copy and hash verification left it — which is warm-to-hot, so the SATA restart number is
  if anything flattering to SATA.
- No swap-growth re-measurement after migration. Both lanes were already at `memory.max=max` after
  the earlier cgroup fix (HOLD-03).
