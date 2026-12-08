Round 2. You reviewed this baseline earlier and returned 16 findings. I accepted 5 as real defects and fixed them; the rest I recorded as provenance/verifiability limitations rather than fixing. This round has two jobs, in order.

JOB 1 — verify the fixes, do not take my word for them.

- BLOCKER stale checksum: MANIFEST.sha256 now lists launch.sh as c492e211…. Verify every entry in MANIFEST.sha256 actually matches the file in ./inputs. Say OK or name the mismatch.
- verify.sh: replaced by verify.py (wrapper execs it). Check for NEW false-PASS paths you can still construct: wrong GPU / CUDA_VISIBLE_DEVICES unverified; a process whose argv matches but whose environment or device differs; a port served by an unrelated llama-server build that happens to match the hash; `pid_for_port` fallback matching the wrong process when two lanes advertise the same port string; `argv_value` returning the first match for a flag that legitimately appears twice; cgroup path resolution for nested cgroups; --allow-pid-mismatch misuse. Also check the PARTIAL exit code cannot be mistaken for success by a caller that only tests `!= 0` vs `== 0`.
- ENG05 grader: denominator fixed at 27, groups isolated. Verify the tie arithmetic by hand again: 2,000,001/20,000 and 2,000,003/20,000 to 4 dp HALF-EVEN. Then state whether any incorrect implementation can now score 27/27, and whether any correct implementation of the stated contract can score less than 27/27. If a wrong implementation still passes, give it.
- launch.sh/rollback.sh/units: launcher now passes --repeat-penalty 1.0 and --repeat-last-n 64. rollback.sh starts a unit that is now archived under units/. Is the rollback restorable from these files alone? Name anything still missing.

JOB 2 — one design question, answered concretely.

Given: one host, two RTX 5090s, one model family (Qwen4-35B-A3B GSQ-RCO IQ3_S, 262144 ctx, FP16 KV, MTP depth 2), a frozen reference configuration, and a restart cost of ~16 s from NVMe (cold cache, no prefix reuse after restart). Experiments to run: reasoning effort (4 levels), temperature (4 values), engram precision (Q8 vs BF16), MTP depth (off/1/2/3), context (3 tiers), and LoRA adapter on/off with a scale sweep.

Give me the smallest executable schedule that produces interpretable results: what to pin across arms, what to randomise or interleave, how many paired repeats before ranking, and which of these variables can share a lane session without invalidating the comparison because they are per-request rather than per-server. Be specific about which settings are per-request in llama.cpp server (sampling, reasoning budget) versus launch-time only (KV type, MTP depth, context, FA, batch). If any of my planned arms cannot be made matched, say so and give the alternative.

Rules: cite file/field for every JOB 1 finding; severity BLOCKER/MAJOR/MINOR; for each, the minimal fix. Max ~900 words. No preamble, no restating my message.
