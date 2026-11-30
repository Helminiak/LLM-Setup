# 5090FE model commissioning at 128K

Continuation of checkpoint `2802d0b`. All new runs use one 131,072-token
context. DeepSeek retains the verified 24 GiB GPU expert cache. Production
assignments and configurations are protected. Only verified artifacts from
the recovered owner-approved queue proceed to launch.

## Reconciled work

| Work package | Disposition and evidence |
|---|---|
| DeepSeek V4.1 Flash 1017 IQ2_XXS | Pinned weights, Engram and BF16 projector verified. Existing 128K retrieval, Hermes tool, coding smoke, still-image and live lifecycle receipts are retained. Matched short champion comparison remains. |
| Strata on the existing Healed Coder checkpoint | The strict import gate rejects the embedded MTP geometry and nine draft tensors. The target-only CPU prototype preserves the target inventory, with runtime fidelity still unverified. No repeat of the rejected import. |
| Strata R01 on owned Flash-Next GSQ-RCO IQ3_XXS | Startup and isolated llama-swap completion passed at 128K. Engineering accuracy failed. See the evidence below. |
| BASALT Flash-Next UD-IQ4_XS and UD-Q4_K_XL | Previously installed. The later November 21 owner directive says to leave BASALT retired. A restore began before that directive was recovered. IQ4_XS passed SHA-256 and Q4_K_XL is partial. The restore stopped, and the files remain isolated from all launch profiles. |
| Signal 3.8 Flash-Next AP-IQ4_XS | Previously authorized. The original exact-size download failed publisher SHA-256 and was quarantined. A clean copy and matching BF16 projector are queued at the original pinned revision. |
| Tiel Coder and Qwen Turbo | Prior engineering comparison rejected promotion. Tiel already passed the near-full 128K context test. Preserve the existing candidate records. |
| Qwen3-Coder-30B-A3B Q5_K_M | Prior 128K engineering qualification scored below the Healed Coder champion. Preserve the existing result. |
| Ultimate Heretic 2.1ARA Q8_0 | Existing 128K FP16 launch, native tools and vision, and scored engineering package. Preserve its result and limitations. |
| DaisyRose vs. DavidAU | The prior 64K tournament closed without a supported winner. The record specifies not to restart it automatically. |
| HF scout suggestions and November 11 intake proposals | Discovery feed and pending proposals. No owner approval or exact selected transfer was found for these entries. |

The BASALT restore left one verified 97,645,345,884-byte IQ4_XS pack and
81,386,246,144 transferred bytes of Q4_K_XL in the isolated staging directory.
Neither was loaded or registered. The resumed qualification queue excludes
both BASALT packs.

Primary records are the [Tandem checkpoint](https://github.com/Helminiak/LLM-Setup/pull/33#issuecomment-7270395888), [Strata screen](https://github.com/Helminiak/LLM-Setup/pull/32), [Signal admission](https://github.com/Helminiak/LLM-Setup/blob/42bf9acfa34766865cb30c5ff2351ee84e6131ba/docs/signal/integrity-admission-2026-11-15.md), [Tiel and Qwen Turbo comparison](https://github.com/Helminiak/LLM-Setup/blob/87499514cc649ebdd406f578bad0cf9e9ecaae2a/results/candidates-2026-11-22-tiel-qwen-mtp/REPORT.md), and [P7 model research](https://github.com/Helminiak/LLM-Setup/issues/19).

Project Maya v1.1.86 offers a separate DeepSeek 1017 quantization. The
authorized ISTA checkpoint already runs under the pinned Tandem build.
No additional Maya weight is in the recovered queue. [Project Maya release](https://github.com/mw00/project-maya/releases/tag/v1.1.86).

## Matched screen

The short cases use common engineering tolerance, coding and dependency
reasoning prompts. The sequence also uses two frozen P7 coding tasks with
seed 42 and the existing bubblewrap oracle. This is a bounded subset of
the historical suite. The screen records exact context, prompt identity,
resource samples and completed cases without writing into the production
gateway. New candidates also receive a grounded fixture round trip, a
native still-image request where supported and a near-full 128K retrieval
request. DeepSeek reuses the completed capability and long-context results.

## Strata R01

Pinned development Strata `8db8753d5585` loaded the original two IQ3_XXS
GGUF shards with the existing native pack, FP16 KV and approximate routing
controls off. The isolated llama-swap route produced `R01_OK`. In the
matched short screen, coding passed. Engineering tolerance and dependency
reasoning both failed the deterministic oracle. The engineering answer
accepted four channels where the specification admits two.

The near-full request returned the exact retrieval and arithmetic answer.
Backend usage and the engine log independently report 130,007 processed
tokens with zero reused. The harness used the Anthropic count endpoint to
size an OpenAI chat request and treated their 40-token template difference
as an accounting failure. Same-template token accounting is unverified.
Model vision is unsupported in this configuration. Tool call capability is
advertised. The pinned routing trace is planning evidence and does not prove
selected-versus-completed expert equality.

Disposition is no promotion. The two GPUs returned to 36 and 20 MiB used
after the owned transient service shut down. Scored cases, launch provenance
and measured telemetry are in [the Strata receipt](evidence/strata-r01-128k-20261130.json).
