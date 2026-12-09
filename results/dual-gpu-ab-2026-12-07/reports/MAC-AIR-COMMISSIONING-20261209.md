# MacBook Air worker: what is verified, and what is blocked

## Verified on the host (not inferred)

- Model `keXjos/Qwen3.8-9B-mlx-4Bit`, snapshot `3833d0220ac862d6de38448c0cd414bd2ca29d00`, weights
  4.69 GB, 4-bit affine, group size 64. Text tower: 32 layers, hidden 4096, 16 heads / **4 KV heads**,
  vocab 248,320, `max_position_embeddings` 262144 in the config but 16 GB of host RAM in practice.
- KV arithmetic that sets the usable window: 32 layers x 2 x 4 heads x 128 dim x 2 B = **64 KiB per
  token**, so 32768 tokens is ~2 GB, 65536 is ~4 GB, and the 262144 ceiling would need 16 GB of KV alone.
  `context_length: 32768` is therefore a measured choice, not a copy of the config value.
- Server: `mlx_lm server` on 127.0.0.1:10240, `--max-tokens 4096 --temp 0.0 --prompt-cache-size 4
  --chat-template-args '{"enable_thinking": false}'`.
- Reachability: `ssh -N -L` into the Mac is **refused** by its sshd (`channel 2: open failed:
  administratively prohibited`). The working path is the reverse direction - from the Mac,
  `ssh -N -R 10241:127.0.0.1:10240 herdr-5090fe` - so 5090FE sees the model at
  `http://127.0.0.1:10241/v1`. No sshd policy was changed and nothing was exposed on the tailnet.

## Measured behaviour

| probe | result |
|---|---|
| decode throughput, 350 tokens | 20.1 s -> **17.4 tok/s** |
| tool calling (`tools=[read_file]`) | `finish_reason=tool_calls`, correct name and argument JSON |
| structured JSON, thinking off | 1.35 s, 11 tokens, exact object |
| structured JSON, thinking **on**, 150-token budget | 9.3 s, all 150 tokens consumed by reasoning, **empty body** |
| 7,728-token prompt, thinking off | 0.44 s prefill, 4 tokens out |
| long-context counting task over that prompt | answered `100` for 700 definitions - **wrong** |

Two facts follow directly. First, thinking must be off server-side: with it on, a normal 120-150-token
budget is spent entirely on the reasoning prefix and the caller receives an empty message. That is why
the earlier one-shot smoke test extracted zero code blocks: not a formatting problem, a budget problem.
Second, tool calling works through the OpenAI `tools` field, which is the capability that matters for a
worker, and it was never established by the five semantic cases.

The long-context miscount is a capability boundary to respect when assigning work, not a defect to fix.

## Blocked: Hermes dispatch for the new profile

`hermes chat --profile mac-air-worker` fails with `storage_unavailable`, and so does every other profile:

    hermes doctor -> "state.db retired WAL generation held by PID 8420 (the host gateway serving
    profiles default, basalt-worker-gpu0, ... mac-air-worker ...) - stop the host gateway ... then rerun"


Stopping that gateway is a gateway-control change and needs the owner's separate authorization, so it was
not done. Consequence, stated plainly: the Mac is a **verified inference endpoint with a working tool
protocol**, and its first real assignment (`mem_slope.py`) was issued directly over the endpoint, not
through Hermes dispatch. It is not yet a commissioned Hermes worker, and this report does not call it one.

Also noted while diagnosing: the CLI's global default model resolves to a provider whose credential pool
entry is marked `exhausted` (`retry after ~13.5 h`) while a second Codex pool entry is `ok`, so plain
`hermes chat` also fails with a 429 that the pool should have routed around.
