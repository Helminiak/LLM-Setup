# Basalt worker-dispatch reliability record (2026-12-15)

Scope: record only; no restart, model reload, guard change or infrastructure investigation performed. Shared production services and guards were left untouched.

Observed during the D1/D2/D3 execution window:
- q15 was completed on the Basalt GPU0 worker path earlier (receipt authored_by basalt-local).
- q46 first attempt was dispatched to Basalt local worker (PID 3056937, log /home/joe/.local/state/ofeb100/logs/corrective-q46.log 0 bytes). It entered the provider API path and made tool/read calls but then stalled in a model call: last agent-log activity 03:53:47 ET, zero task-artifact changes from 03:39 onward, GPU0 utilization 0% when checked, process alive but making no progress for >20 minutes. The run was voided under the existing dispatch-failure rule (no output, no artifact change), authorization restored for the one single-use execution, and the retry on GSQ completed with receipt PASS.
- q39 first attempt was dispatched to Basalt local worker (PID 3105026, log 0 bytes). It emitted no task-artifact changes; agent log showed retrying API call attempt 1/3 with no assistant output; GPU0 utilization 0%; it was killed after the same stall signature and the dispatch was voided; the GSQ retry completed with receipt PASS.
- q30/q46/q49/q87/q91 etc GSQ executions and DeepSeek first-line reviews were unaffected. After two equivalent Basalt failures, Basalt was removed from corrective dispatch (`LOCAL_CORRECTIVE_HOSTS=("gsq",)`), without restarting the shared Basalt model/guard.

Disposition: Basalt local worker path is currently excluded from corrective dispatch due to repeated unexplained stalls on long-context worker calls; GSQ is the active qualified local corrective lane. No production inference setting, model process, guard process or port configuration was changed or investigated. Re-enable Basalt only after a separate bounded health/qualification decision; do not restart it as part of OFEB-100 correction work.

