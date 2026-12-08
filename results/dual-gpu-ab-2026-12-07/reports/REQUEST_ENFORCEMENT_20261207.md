# §11 — actual request enforcement, verified against captured payloads

The directive is specific: *"Verify actual request enforcement rather than relying on profile
settings alone."* Done, and it turned up a trap.

## What the profile claims to send

`~/.hermes/profiles/qwen4-worker-gpu0/config.yaml` (and the GPU1 clone):

```yaml
providers:
  qwen4-local:
    extra_body:
      reasoning_budget_tokens: 16384
      chat_template_kwargs:
        preserve_thinking: true
```

## What the requests actually contain

Captured from the guard (`payload_shape` per request, plus a full rejected payload dumped to
`/tmp/qg_fail.json`). Filtering to genuine worker traffic (`n_tools == 20`, i.e. the Hermes tool
set) across 56 requests:

| field | observed |
|---|---|
| `max_tokens` | **absent** in every worker request |
| `reasoning_budget_tokens` | **absent** in every worker request |
| `chat_template_kwargs` | **absent** |
| `reasoning_effort` | present |
| payload keys (full dump) | `messages, model, reasoning_effort, stream, stream_options, tools` |

So `extra_body` is **not** being applied to these requests. On GPU1 exactly 2 of 124
tool-carrying requests did carry `reasoning_budget_tokens=16384` — those were my own CLI probes,
not worker traffic.

## Why it has not mattered, and why it is still a trap

The effective budget came out at 16,384 anyway, because the guard's `allocate()` treats a missing
`requested_reasoning` as "use `MAX_REASONING`", and `MAX_REASONING` happens to default to 16,384.
Two independent things by coincidence agree.

That means:

- the configuration reads as if it controls the reasoning budget when it does not;
- if anyone changed `MAX_REASONING` (say to 8192 to save tokens), the profile's 16,384 would **not**
  compensate — it would silently do nothing, and the change would look like it had no effect;
- conversely, if someone deleted the `extra_body` block believing it was doing something, nothing
  would change, which would confirm the wrong mental model.

`preserve_thinking` is also not being sent, but the lane is started with `--jinja` and this build
reports *"chat template supports preserving reasoning, it is enabled by default"* — so thinking is
preserved by the server default rather than by the profile.

## What I did about it

- Documented rather than "fixed": the guard is the enforcement point and it works, so the profile
  block is redundant, not broken. Removing it would be a config change with no behavioural effect,
  and leaving a comment beats churning profiles during a qualification window.
- Both lanes were verified live: `max_tokens` and `reasoning_budget_tokens` in the *outbound*
  request are set by the guard (recorded as `max_tokens`, `reasoning_budget` in every metrics
  record), and `reasoning` is 16,384 on worker turns.
- Recorded here so the next person does not trust the profile block.

## The general lesson

A profile setting that is silently dropped looks identical to a setting that works. The only way to
know which is to read the bytes on the wire. That is why `payload_shape` records `max_tokens_in`
and `requested_reasoning` on every request, and why this check could be answered from evidence
instead of from configuration.
