# MacBook Air M3 16 GB — Magnitude vs MLX, 2026-12-09

Qualification of Magnitude 0.3.24 (`magnitude-cli-only-darwin-arm64`, pinned) against the existing
MLX `mlx-lm` worker on the same host, same model lineage, same prompts and graders.

- **Full report:** [`../../docs/macbook-air-magnitude-qualification-20261209.md`](../../docs/macbook-air-magnitude-qualification-20261209.md)
- **Host:** MacBook Air `Mac15,12`, Apple M3, 16 GB unified, macOS 27.2.1
- **MLX baseline:** `keXjos/Qwen3.8-9B-mlx-4Bit` rev `3833d022…`, mlx 0.32.5 / mlx-lm 0.32.2 (Python 3.12.16)
- **Magnitude arm:** `empero-ai/Qwen3.8-9B-Distill-GGUF` Q4_K_M rev `760121cd…`, file sha256 `df13d660…`
- **Arm B:** `magnitudedev/Qwen4-35B-A3B-GGUF` NVFP4 rev `8cc98e98…` (45.58 GB, DFlash2 drafter, PLE table streamed from shard 2)
- **Raw evidence:** `raw/` (suite JSON for both arms, Hermes usage JSON, run logs, sustained-load series, planner output)

Reproduce: `bench.py` and the small drivers are in `scripts/`. All requests are OpenAI
`/chat/completions`, temperature 0, `reasoning_effort: none` except the reasoning probes.

Disposition: `TESTED`, not promoted. MLX remains the production engine (68.3 vs 52.7 accepted
tasks/hour); Magnitude is the long-context option; Qwen4-35B-A3B is a batch worker only.
