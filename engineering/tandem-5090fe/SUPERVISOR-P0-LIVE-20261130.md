# P0 live commissioning handoff

**PAUSED.** Reconciled on 5090FE at 2026-11-30 16:03 UTC from transfer
commit `fecaba6a6911648d3224cce110fe3465315e4254`. No new inference, transfer,
software change or worker dispatch was started in P0.

## Runtime and artifacts

- The Signal downloader and the serial queue ended at 13:42:48 and
  14:36:03 UTC respectively. The two BASALT transfers had already been
  paused as a work package. The BASALT IQ4_XS file is complete and verified,
  while Q4_K_XL remains partial. The commissioning services have no main
  PIDs, there is no commissioning timer or orphan process, and ports
  18091, 18161, 18281, 18282 and 19010 are clear.
- Production llama-swap remains active on :8080 (PID 3592, `/running`
  empty). CPU Hindsight remains active on :8091 (PID 3629). DR100 is
  inactive as observed. Neither production nor Hindsight was changed.
- The GPU lease record is `RELEASED` with cleanup verified, no executor,
  and no observed lock holder. No GPU compute process is listed. Idle
  usage is 36 / 20 MiB and utilization is 0% on both cards.
- Live llama-swap SHA-256 is
  `cfdfde4c01b211077a5a2d495f5fb35255328f734dc59a112ff56c099ea3f048`.
  Installed DeepSeek Hermes profile SHA-256 is
  `445c0d50b0b731f67acb9f3504a43198106369f4cbff8c94e46fd51a7dd25ddf`.
  The 24 GiB DeepSeek configuration and both existing champions were preserved.

The pinned Signal transfer **passed** the full publisher hashes as recorded
in the downloader journal, with matching file sizes on disk. The destination
is `/mnt/llm/model-candidates/commissioning-signal/` and the Hub revision is
`c01924df1459d6c201fd6d61560432712448f6a6`.

| Signal artifact | Bytes | Publisher SHA-256 verified by the downloader |
|---|---:|---|
| Signal-3.8-Flash-Next-AP-IQ4_XS.gguf | 90,447,294,816 | `7fadb6b29035377204aed0d0085d3f58cc65fc7b4c3aa79f8f3f84fdfc304529` |
| mmproj-F16.gguf | 904,004,128 | `f456cd796fdbdef0cadb22710b54e0071b6cdf22c07963365baa898267aec517` |

BASALT remains retired. The verified 97,645,345,884-byte IQ4_XS file and
81,386,246,144-byte Q4_K_XL partial file remain under
`/home/joe/models/commissioning/basalt/`. Neither was loaded or
registered. Leave both in place pending an explicit storage decision.
Observed free space was 111 GiB on root and 9.7 GiB on SATA.

## Completed 128K runs

All five isolated runs reported 131,072 tokens and stopped their owned
servers. The reference scores below describe this bounded screen and
leave the prior champion dispositions in place.

| Model | Disposition |
|---|---|
| GSQ-RCO Healed Coder | 3/5. Engineering tolerance and P7 pack-batches failed. |
| Gyro-L Abliterated | 2/5. Engineering tolerance, dependency reasoning and P7 pack-batches failed. |
| DeepSeek V4.1 Flash, 24 GiB | 3/5. Engineering tolerance and dependency reasoning failed. Both frozen P7 coding tasks passed. Retain the previously verified 128K capabilities. |
| Signal AP-IQ4_XS | 5/8. Isolated startup, native still image and grounded fixture tool passed. Near-full exact retrieval passed at 130,059 uncached tokens. Engineering tolerance, dependency reasoning and P7 pack-batches failed. No promotion or live Hermes registration. |
| Strata R01 | Follow-up fixture tool passed. Vision remains unsupported. Earlier engineering and reasoning failures still rule out promotion. Exact retrieval at 130,007 uncached tokens is preserved, with the cross-renderer accounting limitation. |

The sanitized result includes per-case outputs, raw receipt SHA-256 values
and resource measurements. Raw traces and separate test configs remain at
`~/.local/state/model-commissioning-128k-20261130/<role>/`.
The earlier Strata raw run remains at
`~/.local/state/strata-5090fe/128k-20261130/`.
[Sanitized 128K result](evidence/supervisor-p0-128k-results-20261130.json).

## Transfer and resume

The outgoing session is Codex on 5090FE, Herdr `t16d`, with no active
commissioning claim on that terminal. Idle `t166` carries the stale
`tandem-opt-20261130` claim from former lead `t165`. Release only that
stale claim after GitHub readback. The incoming session and model are
owner-selected and unassigned. Current five-hour and weekly cloud quotas
were not measured. A Strata worker reported a quota limit earlier. No
fallback or reset time is independently verified for the incoming session.

The replacement should perform P1 delegation and budget verification
first, under one claim for the existing task. Use these read-only commands:

```sh
cd /home/joe/tandem-commissioning
git fetch origin engineering/tandem-5090fe-20261129
git show origin/engineering/tandem-5090fe-20261129:engineering/tandem-5090fe/SUPERVISOR-P0-LIVE-20261130.md
gh pr view 33 --repo Helminiak/LLM-Setup --json headRefOid,url
hc ls --all --label task=tandem-opt-20261130
systemctl --user list-units --state=running 'commissioning-*' 'strata-*' 'tandem-*'
jq '{status,cleanup_verified}' ~/.local/state/inference-research/gpu-lease.json
```

Remain paused until explicit owner authorization for P8. The old serial
queue completed and should stay stopped. Compare each preserved
`<role>/result.json` and its case statuses with the sanitized receipt before
planning a new run. After approval, use a fresh output directory and the
existing lease guard for any specifically authorized 128K follow-up. No
Signal transfer or completed near-full retrieval needs repeating. Pending
technical decisions are a targeted engineering-accuracy follow-up,
completed-expert trace instrumentation, and an independent Signal review
before any promotion. BASALT cleanup and all production promotions remain
owner decisions.
