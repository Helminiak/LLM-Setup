# Fleet dashboard metric definitions

The unit of throughput is accepted backend output tokens per second. The collector does not treat speculative draft tokens, prompt tokens, or an endpoint alias as a second output lane. A backend decoded-counter increment is an observed output-token count; it is not asserted to equal delivered API usage when a backend does not provide a final usage receipt.

| Display | Definition | Coverage rule |
| --- | --- | --- |
| Current fleet TPS | Sum of the latest valid TPS for each unique physical inference lane, captured within 2.5 seconds | Unknown/stale lanes are excluded and lower coverage; their TPS is never set to zero |
| Engineering TPS | Same sum, restricted to admitted engineering-role lanes | CPU Hindsight is infrastructure and excluded |
| Average fleet TPS | Sum of observed output-token deltas in the selected wall-clock window divided by window seconds | This is **effective wall-clock throughput**, not an average of worker averages; missing deltas make it incomplete |
| Peak fleet TPS | Maximum one-second sum of temporally aligned latest lane TPS values | It is not the sum of each model's separate peak; incomplete coverage remains flagged |
| Window output tokens | Sum of observed accepted backend output-token deltas across unique lanes | Unmeasured output is not inferred from TPS |
| Model window average | Observed model/configuration output tokens divided by selected wall-clock seconds | Shown in the legend and model row only where counters exist; idle seconds remain in the denominator |
| Model peak | Maximum measured TPS for that exact model/configuration in the selected window | Rolled-up windows use the stored native-sample peak, not the peak of bucket averages |
| Last-run TPS | Last completed request's observed output tokens divided by sampled decode time | Labelled approximate when derived from polling; retained after idle under the exact configuration/session |
| Active/queued requests | Fresh backend slot counts, independent of whether decode TPS is known | A `≥` prefix marks a lower bound when a lane is missing or its count is unknown |
| Loaded/generating models and active workers | Counts of confirmed current lane states; generating includes background CPU, while active workers excludes it | A `≥` prefix marks partial host coverage; no reporting hosts gives unknown, not zero |
| Measured accelerator utilization | Arithmetic mean of available NVIDIA GPU utilization percentages | The KPI includes `measured/4` coverage for GPU 0, GPU 1, MINI and Metal. Metal GPU activity is currently unavailable; missing devices are excluded, not assumed idle |

Confirmed idle produces a measured `0.0` TPS sample. Prompt processing, loading, offline, and unavailable states do not produce a zero decode sample unless the backend explicitly confirms idle. A stale snapshot keeps identity and age but clears current TPS, request counts and activity readings. Historical samples are keyed by host, physical device, lane, model, configuration fingerprint and server session. The browser breaks lines across null samples and telemetry gaps.

The SQLite retention target is 24 hours of raw samples, seven days of one-minute aggregates and 30 days of five-minute aggregates. Maintenance compacts completed buckets and prunes expired records. These limits describe stored observation, not guaranteed complete measurement. Prompt-processing TPS, time to first token and delivered-token exactness are shown only when a backend supplies reliable values; unsupported fields remain unavailable.
