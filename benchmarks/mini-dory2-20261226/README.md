# MINI-PC: Dory 2.0 vs Bonsai — 2026-12-26

**Disposition: REJECTED — retain Bonsai 2.5 27B PQ2_0 in production.** Owner decision 2026-12-26 19:48 ET: stop Dory evaluation, retire candidate artifacts, retain benchmark evidence. No promotion or automatic requalification. The results below are the measured local comparison, not publisher results.

## Provenance
- MINI-PC: GTX 1080 Ti (11 GiB, SM61), driver 582.78, CUDA 12.9, MSVC 19.44.
- Bonsai 2.5 27B PQ2_0, Prism engine 5d80cff, 64K context, Q4 KV; model SHA-256 `103a11c94324029d8bae3f8152f30bba414730064cfb77438f8589db72e1aa85`.
- Dory 2.0 4B Q5_K_M, candidate revision `82f9f792d1194b9a57a201416a5fd491e70b924f`, model SHA-256 `ddfb10832bf785a4ea1abb06078384f5e4f6e3e458f13d0c14a388f819b26f05`, 3,239,117,536 bytes; runtime llama.cpp PR #32766 commit `c7a2009584dce855eb7dece379010e89f1ceb521`; executable SHA-256 `a14aa77e4d49aaf9b8d937fec1799afb7d8bc64a541324f46e26801ccb11333e`.
- Frozen core cases SHA-256 `43493c0c0614064d090b68ec4c2e1c123af2c38873d8f3c6911fb936e6191e3a`; source summary SHA-256 `360d281482e4438edd34da5adcef9145cb70bf6672fe44b6eff899dd2cd5d97a`. Raw evidence and verification retained on MINI-PC.

## Matched 14-case Hindsight extraction/summary/recall/structured-record evaluation
64K, temperature 0, top-p 0.95, seed 42, completion cap 1200 (1000 abstention).
| Configuration | Accepted | Required claims | False assertions | Truncated | Completion tokens | Wall seconds | Completion tok/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bonsai incumbent | 13/14 (92.9%) | 67/74 | 0 | 1 | 5697 | 173.93 | 32.75 |
| Dory k=2 | 10/14 (71.4%) | 53/74 | 0 | 4 | 10693 | 382.18 | 27.98 |
| Dory k=4 | 10/14 (71.4%) | 53/74 | 0 | 4 | 11065 | 648.42 | 17.06 |

Dory used 1.88×/1.94× incumbent completion tokens and 2.20×/3.73× elapsed time; k=4 yielded no accuracy gain. Dory's four failed cases were incomplete reasoning (fact extraction, two contradictions, abstention). Doubling the output cap to 2400 recovered only 1/4; remaining three still truncated.

## Separate thinking-disabled long-context retrieval
| Configuration | Prompt tokens | Retrieval | Wall seconds | Prompt tok/s | Decode tok/s | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| Bonsai 64K | 58041 | 4/4 | 362.503 | 162.8 | 11.7 | 8668 |
| Dory k=2 64K | 58160 | 4/4 | 94.950 | 630.3 | 23.7 | 4222 |
| Dory k=4 64K | 58160 | 4/4 | 156.902 | 382.0 | 14.3 | 4248 |
| Dory k=2 131072 | 120276 | 4/4 | 280.835 | 433.8 | 18.7 | 5358 |

Bonsai thinking-default 64K retrieval separately truncated at 768 tokens (0/4). Dory k=2 optional engineering/tool grounding passed 6/8; both failures were truncation. Long-context advantage is real but does not overcome the Hindsight workload quality/efficiency regression.

## Verification and limitations
Independent Codex review ACCEPT_WITH_CAVEATS; deterministic artifact verification and raw summary reconciliation PASS; Dot independently summed per-case saved grades and completion tokens. Small synthetic suite, Dory model-card temperature 1.0 not tested, Bonsai 2400-token failure not retried, 131072 tested only k=2, long tests thinking-disabled. Ten transient HTTP 503s during isolated pause windows; reported incumbent restoration and remote inference resumed. No production configuration changes or promotion. Do not infer full engineering qualification.

Source: [issue #36 qualification closeout](https://github.com/Helminiak/LLM-Setup/issues/36#issuecomment-8107817180). Retain original raw JSON, fixtures, logs, hashes, provenance, and reviewer evidence. Record cleanup result separately; this document does not assert deletion occurred.
