# Historical qualification revalidation — 2026-12-12 (5090FE, DDR5-6400)

Owner authority: the 2026-12-12 P0 historical-qualification-revalidation directive.
This directory is evidence for issue
[#36](https://github.com/Helminiak/LLM-Setup/issues/36) and
[#25](https://github.com/Helminiak/LLM-Setup/issues/25). It is not a new registry; the
classification below is posted to those existing records.

Nothing in this directory promotes, deploys, merges or merges-to-production anything. No
model was loaded, evicted, restarted or reconfigured to produce any measurement here.

## 1. Why the historical results are in question

The host demonstrated silent memory corruption at DDR5-6800:

```
2026/12/11-22:37:53(EST) Report Error: miscompare : DIMM Unknown : 1 : 35s
    read:0xa55a5aa5a55a5ae5, reread:0xa55a5aa5a55a5aa5 expected:0xa55a5aa5a55a5aa5
2026/12/11-22:39:58(EST) Status: FAIL - test discovered HW problems
```
(`/home/joe/work/p0-stability-20261210/evidence/p0-stability-20261210/maintenance-20261211/memory-test-20261211/sat2.log`)

A 40.96 GB artifact also returned three different SHA-256 values in three passes over ~40
minutes on 2026-12-11 before stabilising on the manifest value
(`maintenance-20261211/ASSET-INTEGRITY-20261211.md`), which is the same class of event.

DDR5-6400 at 34-45-45-108 then passed 60 min StressAppTest and 7 h y-cruncher VT3 with zero
errors, zero throttle events and a swap-pinned cgroup
(`~/.local/state/memqual-20261212/logs/REPORT.md`, verdict
`PASS: 60 min SAT + VT3 with zero errors`). The owner accepted that configuration.

**Exposure window.** No lower bound can be derived: the overclocked, non-ECC, four-DIMM
configuration has been in effect since before any qualification record was written, and the
first *direct* evidence of corruption is 2026-12-11T22:37. Everything computed on this host
before the DDR5-6400 boot (2026-12-12T01:07:05, boot_id `ad89f390-65e7-491a-b552-8fb729a4b208`)
therefore carries **unknown computational integrity** — including results that look
self-consistent. The upper bound is exact; the lower bound is not, and is not claimed.

## 2. Artifact verification against independent references

Local digest recomputed from the bytes in one fresh pass and compared with a value that was
**never computed on this host**: the Hugging Face LFS oid read from the HF API at a pinned
revision. A repeated local hash would not have been evidence; the remote oid is.

| Artifact | Local SHA-256 | Independent reference | Result |
|---|---|---|---|
| foundation `…GSQ-RCO-IQ3_S-00001-of-00002.gguf` (16,613,949,728 B) | `8f6eca998b30c253…92beb6e` | HF `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` @ `59927ab1c064e8e822557d052bc92023ec7e26c3` LFS oid | **MATCH** |
| engram/PLE `ngram/…-ngram-BF16.gguf` (40,960,917,696 B) | `7acac59cc1bc60d7…45f70ad49` | same repo/revision, `ngram/` LFS oid | **MATCH** |
| mmproj `…BF16.gguf` (902,822,048 B) | `93d26db1c905ea7f…ad123d69a` | same repo/revision LFS oid | **MATCH** |
| Basalt pack `Qwen4-35B-A3B-NVFP4.basalt` (34,384,262,390 B) | `713ac2fbcf8e6a97…cddcd8f646c` | HF `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt` @ `3d7ac37200e3fd38219cca163f1fd4c3261b807d` LFS oid, and that repo's `SHA256SUMS` | **MATCH** |
| Basalt companion files (`README.md`, `config.json`, `SHA256SUMS`, `qwen4exp-40x256.prof`) | — | byte-for-byte fetch of the same revision | **IDENTICAL** |
| engine `build-sm120/bin/llama-server` (115,048,264 B) | `3c95726a12706a75…7b98c5e4` | **none exists** — a locally built binary has no upstream oid | local manifest only |

`artifact-verification/README.md`, `config.json`, `SHA256SUMS` and `qwen4exp-40x256.prof` are upstream files reproduced byte-for-byte at `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt@3d7ac372`; any production or benchmark claims inside them are the publisher's and are not established by this record.

Machine-readable: `artifact-verification.json`.

Consequence: the two production models' weights, the PLE engram, the projector and the Basalt
pack are now bound to published, off-host references. The **engine binary is not**, and no
amount of re-hashing makes it so. It stays classified `requiring revalidation` (§4).

Engine provenance that *is* established: the build tree
`…/qwen4-35b-a3b-20261204/llama.cpp` is at `72a780e6a6b5e64aee96379f67765760003d7948` with a
clean working tree, and the binary self-reports `version: 1.1.0-dev (build 1, commit 72a780e)`.
That binds the binary to a pinned source, not to an independently built one. A bit-comparable
rebuild was not attempted in this pass.

### 2b. Candidate adapters checked the same way

The P0 arm depends on the FreeHand adapter, so the adapter set was checked against published LFS
oids rather than trusted (local digest → HF oid at the pinned revision):

| Local file | Local SHA-256 | HF reference | Result |
|---|---|---|---|
| `loras/incoming/Qwen4-35B-A3B-FreeHand-LoRA-F16.gguf` | `ef65ec7e1c07e137…` | `jamesarslan/Qwen4-35B-A3B-FreeHand-LoRA` @ `7f6d5f82afce` | **MATCH** |
| `loras/qwen4-pi-agent-v3-lora-f16.gguf` | `a5f6a4c7c62042cf…` | `jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA` @ `8c7bd7f57076` `…v3-LoRA-F16.gguf` | **MATCH** |
| `loras/incoming/pithermes.gguf` | `e8a9281464c8e126…` | `dymoo/Qwen4-35B-A3B-Pi-Hermes-Concise-LoRA` @ `102f5e0653ed` `gguf/…v3-f16.gguf` | **MATCH** |
| `adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf` | `017e35fd7c0659c8…` | same repo, `…unmerged-f16.gguf` | **MATCH** — so this file is the upstream unmerged artifact, not a local conversion |
| `loras/incoming/ompv3.gguf` | `be8617a284b66a6f…` | `wolfiesch/Qwen4-35B-A3B-omp-v3-lora` @ `06c6afa80e7f` | **MATCH** |
| `loras/incoming/atomicpi.gguf` | `135fa675f82ff839…` | `AtomicChat/Qwen4-35B-A3B-Pi-LoRA` @ `ae51b31112e4` | **MATCH** |
| `loras/incoming/swiftfly.gguf` | `440995fd6b21d081…` | `ponzles/Swiftfly-2.0-…-LoRA-GGUF` @ `b6be31c44100` | **MATCH** (still not runnable: 120/310 targets unresolved) |
| `loras/incoming/termhermes.gguf` (57,034,752 B) | `a2b496ec7722c0cb…` | `rdsm/qwen4-35b-gguf-terminal-hermes` @ `35a853a92cc2` `qwen4-35b-terminal-hermes-lora-BF16.gguf` | **MATCH** |
| `loras/incoming/termhermes-fused.gguf` (80,623,840 B) | `e54c532ddb7f2b58…` | same repo, `qwen4-35b-terminal-hermes-lora-fused-qkv-gate-BF16.gguf` | **MATCH** |
| `loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf` | `6089d685da82553d…` | none — local conversion | **regenerate** |
| `loras/kvlink_glue_dpo_v4_nomoe.gguf` (38,706,368 B) | `ffd038b2b47dceaf…` | `MATLOWAI/kvlink-glue-dpo-qwen4-35b-a3b` `gguf/kvlink_glue_dpo_v4_nomoe.gguf` | **MATCH** |

Correction after checking rather than assuming (both of my first-pass guesses were wrong): the
dymoo `unmerged` file, `termhermes-fused.gguf` and `kvlink_glue_dpo_v4_nomoe.gguf` are **all**
upstream artifacts whose bytes match published oids. Exactly **one** adapter file has no published
counterpart and needs regeneration: `converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf`
(`6089d685…`, 100,302,304 B, close to but not equal to the dymoo v3 file). Every other adapter used
by the queue is now bound to an off-host oid, including FreeHand for the leading P0 arm.

Side finding, recorded because it affects any re-test of that arm: the 2026-12-11 screen addendum
pairs the fused-qkv-gate file's size (80,623,840 B) with the *unfused* file's digest (`a2b496ec…`).
The correct pairing is fused `e54c532d…` at 80,623,840 B, unfused `a2b496ec…` at 57,034,752 B. The
arm was measured under a `fused-qkv-gate` label, so the artifact it actually loaded needs to be
confirmed from the run's own argv before that result is re-used.

## 3. Locally derived artifacts inside the exposure window

| Artifact | Derived how | Integrity route | Disposition |
|---|---|---|---|
| `qwen4exp-40x256.prof` (beside the pack) | publisher file, not local | byte-identical to HF @3d7ac372 | **independently verified** (and not the runtime input — the engine opens its own tree copy `ac2ea854…`) |
| `…/loras/converted/qwen4-pi-hermes-concise-fused-qkvgate.gguf` | local converter from upstream adapter | regenerable | **regenerate** (cheap) before any use |
| `…/adapters/qwen4-dymoo-pi-hermes-concise-unmerged-f16.gguf` | upstream unmerged GGUF (not local) | HF oid check (§2b) | **independently verified** |
| `…/loras/kvlink_glue_dpo_v4_nomoe.gguf` | upstream published GGUF | HF oid check (§2b) | **independently verified** |
| `…/loras/qwen4-pi-agent-v3-lora-f16.gguf` | upstream F16 GGUF (published) | HF oid check | verify oid, no regeneration |
| `…/loras/incoming/*.gguf` (FreeHand, pithermes, atomicpi, swiftfly, ompv3, termhermes, termhermes-fused) | downloaded upstream F16 GGUFs | HF oid check (§2b) | **independently verified** |
| engine `llama-server` build-sm120 | local build of pinned upstream | source pinned+clean; behaviour exercised by every graded run | **requiring revalidation** (bit-comparable rebuild, low priority) |
| patched-MTP trees (`qwen4-p0-20261206`, `dflash2-20261205`, `build-mtp`) | local builds/patches | source not pinned to an upstream commit for the patch itself | **requiring revalidation**, only if the MTP arm is re-run |
| `results/**` measurements, qwenguard metrics | measurements, not artifacts | cannot be hashed into validity | **requiring revalidation** (re-measure, do not repair) |
| `tools/campaign` harness + `suites/eng-core.jsonl` + `checks/*` | locally authored code and criteria | executable self-test of the graders | **independently exercised**: `selftest_checks.py` → 10/10 PASS (correct answers accepted, wrong answers rejected, both directions) |

Regeneration is only justified where the artifact cannot be established any other way *and* is
still relevant. Merged/fused adapter GGUFs are cheap to rebuild from verified upstream
adapters, so they are regenerated rather than trusted. A 40 GB engram is not regenerated: its
upstream oid settles it.

## 4. Classification of historical results

**Retained** (used as-is; no revalidation needed for the claim they support):

- Hardware facts independent of computation: BIOS 1.J0, microcode 0x137, DDR5 population, RAPL
  limits, boot ordering, unit configuration, argv, guard route `:19097→:19297` / `:19098→:18999`.
- Artifact identity records that are now confirmed by off-host oids (§2).
- Negative/limit findings that do not depend on arithmetic correctness: single-GPU fit limits
  (UD-Q5_K_XL 43.2 GB, UD-Q8_K_XL 61 GB > 32.6 GB), Magnitude `darwin-arm64` only, repos with
  no GGUF files, safetensors-only adapters with no local torch.

**Independently verified** (a second party or an off-host reference established the claim):

- Foundation, PLE engram, mmproj, Basalt pack and its companion files (§2).
- Harness criteria: the graders accept the correct answer and reject the wrong one, 10/10.
- BASE-GSQ-001 manifest revision history and the recovered defects DIV-01…DIV-07 (each had an
  independent reviewer).

**Requiring revalidation** (retained as history, not as established computational integrity):

- Every performance number: 98.38 t/s DFlash2, 64.44 t/s baseline, 154.3 / 106.7 / 328
  accepted-per-hour, 488/1,142/406 t/s Basalt decode rows, 325.3 accepted/hr historical.
- Every acceptance/quality rate: 27/48, 28/48, 19/24, 14/24, 51/51, 72/72, 9/10, 8/10.
- All per-arm dispositions from the 2026-12-11 screen (59 arms) — including the retirements,
  because a retire decision is an arithmetic conclusion from possibly corrupt measurements.
- The engine binary, the patched-MTP builds, and the three locally converted adapter GGUFs.

**Superseded** (explicitly replaced; do not cite):

- "DFlash2 is quality-neutral" → withdrawn 2026-12-06 (3/3 deterministic repeats: 8/10 vs
  10/10) and superseded by the corrected statement that it costs quality.
- "dymoo cuts agent wall-clock ~20× / 100× less reasoning" → withdrawn as a harness artefact.
- "archived control 19/24 ≈ 149 accepted/hr" → not reproducible on 2026-12-11; superseded by
  the same-session control 14/24, 100.3/hr.
- `HOLD-07` (engram mismatch) → retracted; A's engram matches upstream.
- "no split keys present" (BASE-GSQ-001 v1.1.1) → superseded by the verified 911+1=912 split.
- Qwen3.6 ~193 t/s attributed to Qwen4 → owner correction 2026-12-05.

## 5. Concurrent production verification, 2026-12-12

Both production lanes were left resident and were exercised **at the same time** with the
existing corpus (`suites/eng-core.jsonl`, six tasks, the suite's own executable graders). Two
independent passes, one at seed offset +100 and one at the seed the archived control used
(offset 0); three concurrent requests per lane per pass. Nothing was unloaded.

| Pass | Basalt (GPU0, `:19097`) | GSQ/BASE-GSQ-001 (GPU1, `:19098`) | Errors | Truncations | Elapsed |
|---|---|---|---|---|---|
| offset +100 | 3/6 accepted | 1/6 accepted | 0 | 0 | 105.9 s |
| offset 0 | 3/6 accepted | 3/6 accepted | 0 | 0 | 114.4 s |

GPU0 peaked 100 % / 372 W / 55 °C; GPU1 peaked 88 % / 310 W / 59 °C; neither lane exceeded its
resident footprint and no unit was restarted (`gpu-telemetry.csv` in each pass directory).

Per task, against the only historical reference that used the same corpus and the same
production configuration (Dec 7 `exp-00-baseline`, BASE-GSQ-001, n=8 per task):

| task | Dec 7 | 2026-12-12 (n=2) |
|---|---|---|
| eng05-fix | 8/8 | 2/2 |
| eng05-fresh | 0/8 | 0/2 |
| eng06-analyser | 4/8 | 1/2 |
| longctx-retrieval | 2/8 | 0/2 |
| num-half-even | 2/8 | 0/2 |
| serialize-contract | 8/8 | 1/2 |

Reading: the production GSQ lane reproduces its historical per-task profile within what n=2 can
distinguish, with one new miss — `serialize-contract` answered with a non-Python first line once
(`SyntaxError: invalid syntax (candidate.py, line 1)`), which did not happen in the eight
historical attempts. At n=2 that is a watch item, not a demonstrated regression. Basalt has no
eng-core history; today's 6/12 is a new reference, not a comparison.

This is a **computational-integrity check, not a quality verdict**: zero transport errors, zero
truncations, graders executing, both lanes concurrent, the same task-level profile as before.

## 6. Candidate revalidation queue

Order of work, not a promise of results. Screening is the existing harness: `eng-core.jsonl`,
4 seeded repeats = 24 graded attempts, same-session control on each GPU, retire on failure,
HOLD on match-or-exceed. Two GPU lanes run concurrently; production is drained at idle and
restored verbatim afterwards, exactly as on 2026-12-11.

**Tier P0 — previously favourable (they were held for review on the strength of a number that
may be corrupt):**

| Arm | Historical claim | Why it leads |
|---|---|---|
| `r29b`/`r39b` UD-IQ4_XS + FreeHand + BF16 PLE, effort high (both ctx 131072 and 262144) | 27/48, 154.3/hr, 4,877 tok/accepted, 0 truncations | only arm that beat control on both acceptance and throughput |
| `r29a`/`r39a` patched-MTP foundation `4177fa74` + Pi-Agent v3 s1.0, xhigh | 28/48, 106.7/hr | highest acceptance measured |
| `r30b`/`r38b` effort `low` as a configuration (both foundations) | 24/48 at 288.6/hr and 22/48 at 291–328/hr | throughput option; decides whether effort is a lever or an artefact |

**Tier P1 — narrowly missed:**

`r32b` batch 1024/256 (14/24), `r44a` rdsm fused terminal-hermes Q8 (12/24 @163.6/hr),
`r14a` KVLink glue-DPO (14/24 @61.9/hr, 8 truncations), `r36b` top_p 0.9 (12/24),
`r12a` MTP depth 3 on v3 (12/24), `r33b` KV cache q8_0 (10/24), `r26b` MTP depth 3 on IQ4_XS
(10/24), `r25b` adapter scale 0.75 (11/24).

**Tier P2 — rejected on an unexplained computational result rather than a demonstrated
deficiency:**

- `r28a`/`r28a2`/`r28b`/`r28b2` — 24/24 requests **errored** (`effort medium` and `effort off`).
  That is a harness/template rejection, not a model failure; re-classify before it stays retired.
- `r41a` omp-v3 (10/24 against a published SWE-bench improvement), `r43a` AtomicChat Pi (9/24,
  7 truncations), `screen-r01b` IQ3_XXS (11/24, 8 truncations), `r45a` termhermes BF16 (10/24).
- Historical single-run claims that were never repeated: DFlash2 98.38 t/s (Dec 3), UD-Q8_K_XL
  9/10, Pi v4 16/24 vs 19/24, "AntonDziuin safe, no benefit".

**Retained exclusions (not re-tested — the reason is independent of arithmetic):**

- UD-Q5_K_XL (43.2 GB) and UD-Q8_K_XL (61 GB): exceed one 5090's 32.6 GB. Resource limit.
- `harness-hub/…xhigh-preview`, `DamiaPoquet/…SecOps-LoRA`: safetensors only, no local torch.
- `Yanyun233/Pi-Agent-v4-Mixed-GGUF`, `ponzles/…Q6_K_XL-GGUF`: repositories contain no GGUF.
- Magnitude 0.3.24: publishes `darwin-arm64` only. Platform incompatibility.
- `ponzles/Swiftfly-2.0`: 120/310 LoRA targets unresolved against the Unsloth tensor names —
  an established software defect in the conversion path, not a model result.
- `reasoning_effort=off` with thinking enabled: chat template rejects it.

## 7. Execution gate

The 48-hour production observation started at **2026-12-12T10:13:37-05:00** (the later of the
two lane starts on the DDR5-6400 boot) and ends **2026-12-14T10:13:37-05:00**
(`OBSERVATION-START-3.json`, receipt `R17-observation-start-3.txt`).

The queue runs **only after that interval closes cleanly**. The reason is mechanical, not
procedural: draining a production lane trips the observation sampler's unit-drift stop
condition, so candidate GPU work cannot overlap the interval.

Escalation: Codex on the MacBook Air only for a favourable result or a materially changed
historical conclusion; Claude only if Codex cannot settle it. No routine failure goes to
either.

## 8. Not claimed here

- Gate E (unattended boot recovery with guard health captured at boot) is **not satisfied**.
  `p0-boot-capture.service` is enabled but has no journal entries and no `R16` receipt exists,
  so it never ran at the 01:07 boot. It needs the next owner-triggered reboot and is not
  claimed by, nor required for, this observation.
- No memory configuration was changed, re-tested or re-derived here; DDR5-6400 is the
  owner-accepted configuration and `dmidecode` is not readable without privilege.
- No production promotion, merge, deployment, model load/eviction, engine modification or
  tuning. No candidate is qualified by this document.
- The `serialize-contract` miss and the sub-`n` rates above are not statistical claims.
