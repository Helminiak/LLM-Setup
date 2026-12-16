# Authentication and subscription-capacity blockers — separate record (2026-12-15)

Status: observed blockers, not an allowance-exhaustion finding. OFEB-100 remains parked; no Codex or Claude adjudication was dispatched. This record is kept separate from the dispute packet and from model/engineering acceptance claims.

## Observed facts (2026-12-15)

- `hermes quota refresh` at 2026-12-15T20:48:29Z:
  - Anthropic: `unavailable (no-credentials)` in the Hermes quota tool.
  - OpenAI Codex: `unavailable (reauth-required)` for the saved `openai-codex-oauth-3` quota account.
  - Raw sanitized status snapshot: `/home/joe/.hermes/profiles/hermes-supervisor/cache/scratch/quota-after-refresh.json`.
- Local official CLI login state:
  - Claude Code: `claude auth status` → `loggedIn: true`, `claude.ai`, plan `pro`.
  - Codex CLI on 5090FE: `codex login status` → `Logged in using ChatGPT`.
  - Codex CLI on MacBook Air (`herdr-mac-air`): `codex login status` → `Logged in using ChatGPT`.
- No provider allowance API response was obtained by the quota tool; remaining subscription allowance/usage is therefore **unmeasured/unverified**. No model call, no review turn, no extra-usage spend and no credential change was made.

## Interpretation (explicit)

`no-credentials` and `reauth-required` in Hermes quota telemetry are credential/route-read blockers in the quota facility. They are **not** evidence that the subscription allowance is exhausted, zero, or unavailable for official CLI use. Conversely, the local CLI login confirmations above do not by themselves verify remaining allowance. The adjudication was parked because capacity could not be verified before spending, not because exhaustion was demonstrated.

## Required resolution

Use an authorized official CLI subscription route only after its remaining allowance/route is verified; repair or authorize the quota credential read if needed. Do not substitute metered API spend, credential relay, proxy, DirectSDK, or paid fallback. Resume OFEB-100 only under explicit owner direction when the pending Q15/Q27/Q46 adjudication can be completed.
