# Authentication and subscription-capacity blockers — separate record (2026-12-15)

Status: Hermes quota telemetry still reports credential/route-read blockers; the official Claude Code and Codex CLI subscription routes were separately exercised and both authenticated and answered. Remaining allowance is unmeasured; no allowance exhaustion was observed. OFEB-100 remains parked; no OFEB adjudication was dispatched. This record is kept separate from the dispute packet and from model/engineering acceptance claims.

## Observed facts (2026-12-15)

- `hermes quota refresh` at 2026-12-15T20:48:29Z:
  - Anthropic: `unavailable (no-credentials)` in the Hermes quota tool.
  - OpenAI Codex: `unavailable (reauth-required)` for the saved `openai-codex-oauth-3` quota account.
  - Raw sanitized status snapshot: `/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/quota-after-refresh.json`.
- Local official CLI login state:
  - Claude Code: `claude auth status` → `loggedIn: true`, `claude.ai`, plan `pro`.
  - Codex CLI on 5090FE: `codex login status` → `Logged in using ChatGPT`.
  - Codex CLI on MacBook Air (`herdr-mac-air`): `codex login status` → `Logged in using ChatGPT`.
- No provider allowance API response was obtained by the quota tool; remaining subscription allowance/usage is therefore **unmeasured/unverified**. At the time of that quota refresh no model call, no review turn, no extra-usage spend and no credential change was made; the later minimal CLI route checks are recorded in the reconciliation section below.

## Live reconciliation of official CLI routes — 2026-12-15T20:18 ET

The owner directed reconciliation using existing approved subscription routes, distinguishing authentication failure, unknown allowance, and actual quota exhaustion, with no paid API fallback and no credential changes. Minimal prompt-only route checks were executed on 5090FE:

| Route | Authentication check | Minimal executed request | Result | Classification |
|---|---|---|---|---|
| Claude Code CLI | `claude auth status`: `loggedIn: true`, `authMethod: claude.ai`, `apiProvider: firstParty`, `subscriptionType: pro`, `planTier: pro`, login expires `2027-01-07T07:59:08Z`; `claude --version` 2.1.345 | `claude -p 'Reply with exactly: OK' --output-format json --max-turns 1` | rc=0, result `OK`, `num_turns: 1`, `is_error: false`, ~1.4 s, model `claude-sonnet-5-5`; no 429/usage error | **Authentication working; actual quota exhaustion not observed; remaining allowance unknown** |
| Codex CLI | `codex login status`: `Logged in using ChatGPT`; `codex --version` 0.162.1 | `codex exec --skip-git-repo-check --sandbox read-only -m gpt-6-astra 'Reply with exactly: OK'` | rc=0, result `OK`; provider `openai`, approval `never`, sandbox `read-only`; 20,016 tokens; no auth/401/429 error | **Authentication working; actual quota exhaustion not observed; remaining allowance unknown** |
| Hermes quota telemetry | `hermes quota status --cached` after refresh | none | Anthropic `unavailable (no-credentials)`; OpenAI Codex `openai-codex-oauth-3` `unavailable (reauth-required)` | **Credential/route-read failure in the quota facility, not authentication failure of the official CLIs** |

Claude's JSON response carries `total_cost_usd: 0.0762639` as a list-cost accounting estimate; the request used the existing `claude.ai` Pro subscription login, not a metered API key. Codex used the existing ChatGPT subscription login (`provider: openai`, `approval: never`), not an API key or paid fallback. No credential file, environment key, OAuth token, proxy, or subscription setting was changed.

The Hermes quota facility still cannot read either provider's allowance; that is a telemetry credential/route-read gap, not evidence of an exhausted allowance. Repairing that quota credential read would require separate authorization because it changes credential/config state.

## Interpretation (explicit)

`no-credentials` and `reauth-required` in Hermes quota telemetry are credential/route-read blockers in the quota facility. They are **not** evidence that the subscription allowance is exhausted, zero, or unavailable for official CLI use. Live checks now show both official CLI routes authenticate and complete a tiny request; remaining allowance is still **unknown** and actual quota exhaustion is **not observed**. The OFEB adjudication remains parked by owner direction, not because authentication failed. Do not substitute metered API spend, credential relay, proxy, DirectSDK, or paid fallback. Resume OFEB-100 only under explicit owner direction when the pending Q15/Q27/Q46 adjudication can be completed.
