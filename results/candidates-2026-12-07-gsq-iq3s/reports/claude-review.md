[cli_invoke] ALLOW claude: claude via cli_native_oauth on verified subscription entitlement is authorized; extra_usage=attested; attestation=/etc/hermes/cli_extra_usage_attestation.json
# Independent review: GSQ-RCO IQ3_S qualification

**Verdict: agree, do not replace production yet.** The stated 262144 cause is wrong, though, and the accuracy gap is not evidence either way.

## Main finding: the "silent exit" was a host-RAM OOM kill

This is proven by the kernel journal:

- At 01:41:37 the kernel logged `CONSTRAINT_MEMCG … Killed process 1725633 (llama-server)`.
- Usage was 4,194,304 kB against a 4,194,304 kB limit, in `hermes-worker-proc_a296e82c150f.scope`.
- The server had been launched from a Hermes worker with `MemoryMax=4G`.

**Production is exposed too.** The 18997 server sits at its own 4 GiB cap, with about 6 GB swapped and 184,791 `memory.max` events. It has had no OOM kill so far. The current 18999 candidate has the same cap.

## Section 6

**1. `COUNT: 3`: probably a real wrong answer, not proven to be a quantization defect.**
- Extraction is unlikely to turn a 2 into a 3 in code that loaded and ran.
- I did not see the harness, prompt or generated code, and the re-run is not in the logs I read.
- The lane defaults to temperature 1.0. If the suite did not override it, each result is one stochastic draw.
- *Falsified if:* the spec is ambiguous about whether `SUM` counts, or repeated runs show production failing at a similar rate.

**2. Depth 3 regression: plausible, but measured once.**
- Depth 3 drafted 2,149 tokens and accepted 814. Depth 2 drafted 1,475 and accepted 794. The third token added almost nothing.
- All nine runs stopped at the 512-token limit, with one run per prompt.
- Greedy outputs differ across configs (reasoning lengths differ), so the work was not identical.
- The "off" median hides a 151 t/s outlier.
- Earlier depth 2 runs of 748–2,150 tokens reached 218–249 t/s with 64–69% acceptance. There is no depth 3 counterpart.
- *Falsified if:* depth 3 wins on repeated, interleaved runs of 2–8K tokens, especially on code.

**3. 262144 exit: not VRAM exhaustion.**
- The prompt cache lives in host RAM (`--cache-ram`, default 8192 MiB), which is double the cgroup limit.
- **Minimal fix:** launch the server in its own systemd unit with an adequate `MemoryMax` (try 16G), outside the Hermes worker scope.
- If the cap must stay, try `--cache-ram 0` and fewer `--ctx-checkpoints`. This may not be enough, and it costs prompt reuse.
- *Falsified if:* it still dies in a unit with headroom.
- "Unstable at 262144" really means "this launch method cannot hold the host memory". It could also happen at 131072.

**4. 16/17 vs 17/17: no detectable difference, and no demonstrated equivalence.**
- One discordant pair gives McNemar p = 1.0.
- Production scores 100%, so the suite cannot show superiority.
- For the one failure, run `h1` at least 20 times per side.
- For non-inferiority with a 5-point margin (one-sided α 0.05, 80% power), you need about 125 paired cases if 5% are discordant, or about 250 at 10%. Repeating the same 17 cases does not count as new cases.

**5. Confounds**
- **MTP:** the A/B candidate log has no draft-acceptance lines across 19 tasks, so it evidently ran without MTP. The depth 2 setup now running has no suite accuracy result here.
- **Speed:** production's NVMe faults and memory-cap swapping can distort prefill and wall time. The 1,218 vs 733 t/s advantage is not established.
- **Hardware:** the two models ran on different GPUs. I could not confirm matching engine builds.
- **Accuracy:** different VRAM footprints are unlikely to affect it.

## Proven vs measured once

| Claim | Status |
|---|---|
| File hashes, n-gram mapping | Reported as checked; I did not re-verify |
| 262144 loads and processes 239,457 tokens without truncation | In the log |
| 239K needle answer was exact | Reported; the log does not show answer text |
| OOM cause | Proven (kernel journal) |
| MTP depth 2 is +14.9% | One small run |
| A/B scores, VRAM and speed | One run |

"Consecutive long requests fail" is also too broad. That server completed 94K and then 72K-token requests before the 239K one.

## Shortest path to a verdict

1. Fix the launch unit for the candidate. Production needs the same fix, which is your call.
2. Freeze the candidate config, including MTP on or off, and sampling.
3. At 262144, run at least 10 consecutive mixed long requests, including 200K+ ones and cache evictions. Require zero exits, correct needles and no `oom_kill`, and record peak host memory.
4. Run `h1` 20 times per side.
5. If that shows no gap, run the paired non-inferiority set of 125 or more cases, interleaved under matched memory limits.

If `h1` fails clearly more often on the candidate, stop there and keep production.

I changed no files and touched no servers. Beyond the logs, I read the bench and launch scripts, the kernel journal and process memory limits. I did not open `claude-review.md` or `codex-review.md`, to keep this review independent.
