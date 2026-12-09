Round 3, different subject. ./inputs has the script that will grade a four-hour qualification run in about 2.5 hours, plus a small real sample of the ledger it reads. Nobody has reviewed the grader. If it misgrades, the interval is wasted.

Read analyse_endurance.py together with endurance2.py (the producer) and ledger_sample.jsonl (real record shapes), and answer only this: what would make the grade WRONG?

Specifically:
1. Does every field it aggregates actually exist on every record it reads? In the sample, `finish` appears on some request paths and not others. Name each field it uses that is missing on some records, and state whether the script would silently treat absence as zero, crash, or skip the row. Missing-as-zero is the failure mode that already poisoned an earlier comparison in this project.
2. Does it compute the interval duration from the ledger, or trust the configured window? If the runner started late or stalled, which does the report show?
3. Are its medians computed over the right denominator? If a lane has 470 requests and 3 failed, are the failed ones in the latency/throughput distributions? Is wall time computed end-to-end or as a sum of per-request times, and does the difference matter for restart/paging effects?
4. Does it distinguish the two lanes, or pool them? Pooling a 131072-context IQ4_XS lane with a 262144-context GSQ lane would make any combined median meaningless.
5. Long-context and streaming records: are they aggregated into the same throughput distribution as short requests? Give the specific line where that happens if so.
6. Does it verify that the two lanes were actually concurrent, or just that both have records? A lane that was down for an hour still has records.
7. Anything that would print a number that looks authoritative but is not: unweighted means over unequal counts, percentiles from fewer than N samples, throughput averaged across models, a PASS/FAIL threshold with no variance.

For each finding: line number, what it does, what it should do instead, and severity (BLOCKER/MAJOR/MINOR). If the script is sound on a point, say "sound" and why in one line. Max ~700 words. No preamble. Do not propose rewriting the whole thing; give the minimal correct fix per item.
