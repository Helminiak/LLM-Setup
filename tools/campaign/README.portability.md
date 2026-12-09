Campaign paths resolve from `CAMPAIGN_ROOT`, or from the script's checkout when
unset. Relative path overrides and relative spec path fields resolve against that
root, independently of the working directory. Builders emit variable references;
the runner resolves path fields before artifact verification and launch. Existing
specs retain their experiment settings and artifact digests.

The common defaults and overrides are in `paths.py`:

| Variable | Default |
| --- | --- |
| `CAMPAIGN_ROOT` | checkout containing the script |
| `CAMPAIGN_MODELS` | `~/models` |
| `CAMPAIGN_BINARY` | `~/.local/bin/llama-server` |
| `CAMPAIGN_BASE` | `<root>/configs/baselines/BASE-GSQ-001` |
| `CAMPAIGN_RESULTS` | `<root>/results/dual-gpu-ab-2026-12-07` |
| `CAMPAIGN_STATE` | `<results>/experiments` |
| `CAMPAIGN_QWENGUARD_STATE` | `$XDG_STATE_HOME/qwenguard`, otherwise `~/.local/state/qwenguard` |
| `CAMPAIGN_LOCK` | `<qwenguard-state>/qualification.lock` |
| `CAMPAIGN_GUARD` | `<base>/handover-guard.sh` |
| `CAMPAIGN_WORKDIR` | `<temporary-directory>/campaign` |
| `CAMPAIGN_RUNS` | `<workdir>/runs` |
| `CAMPAIGN_SPECS` | `<root>/tools/campaign/specs` |
| `CAMPAIGN_SUITE_OUT` | `<root>/tools/campaign/suites/eng-core.jsonl` |
| `CAMPAIGN_MANIFEST` | `<base>/manifest.json` |
| `CAMPAIGN_ACCEPTANCE_OUT` | `<results>/results` |
| `CAMPAIGN_HANDOVER` | `<qwenguard-state>/HANDOVER.json` |
| `CAMPAIGN_RESOURCE_OUT` | `<state>/resource-samples.jsonl` |
| `CAMPAIGN_BASALT_CONFIG` | `~/engines/basalt-gpu0.json` (only read by manifest freezing) |

Set `CAMPAIGN_BINARY` explicitly for a versioned installation and
`CAMPAIGN_MODELS` for an external artifact directory before a real campaign.
Artifact hashes and qualification/handover gates still apply. The baseline's own
scripts may require their deployment configuration; relocating this Python
package does not reconfigure services or grant lane authority.

`CAMPAIGN_ROOT` selects campaign data, never grader identity. `CAMPAIGN_CHECKS`
is reserved for the verified execution environment; an inherited override is
refused. Graders and hidden-suite manifests remain authenticated in the executing
checkout. A missing or untrusted grader yields `infra_invalid`, `accepted=null`.
Selftest fixture artifacts and hidden-test sources remain separate from
production model artifacts.

From a fresh checkout, with no production lane work:

```bash
python3 tools/campaign/provision_hidden.py
python3 tools/campaign/build_suite.py
CAMPAIGN_SPECS="$(mktemp -d)" python3 tools/campaign/build_specs.py
# Built-suite HTTP runner -> grader round trip, then the other four selftests:
python3 tools/campaign/selftest_pipeline.py
python3 tools/campaign/selftest_grading.py
python3 tools/campaign/selftest_checks.py
python3 tools/campaign/selftest_concurrency.py
python3 tools/campaign/selftest_lifecycle.py
python3 tools/campaign/checks/validate_eng_core.py --require-hidden
# Supplemental real-grader proof with mocked HTTP, requiring no sockets or bus:
python3 tools/campaign/selftest_portability.py
```

Pipeline/concurrency require private loopback sockets on 19100/19101; lifecycle
requires the user session bus and launches only its uniquely named CPU fixture
unit. These commands do not qualify an inference runtime. Do not run resource
release, dispatch, manifest freezing, or endurance commands as portability tests.
