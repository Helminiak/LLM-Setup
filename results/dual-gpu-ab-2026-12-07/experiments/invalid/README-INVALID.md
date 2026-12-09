# Invalid arm records, kept as evidence

## exp-31-mtp-patched-v3-20261209T034446.json — grading invalid, not a model result

The arm ran normally (lane healthy, bench valid, 24 requests answered with 0 errors), but
ENG05/ENG06 hidden suites were absent from this checkout, so `eng05_grade.py` and
`eng06_grade.py` failed closed with

    REFUSED: hidden suite not pinned: .../eng/ENG05/hidden/test_ledger_hidden.py does not exist
    (restore it from origin/baseline/base-gsq-001)

Twelve of the 24 attempts (eng05-fix, eng05-fresh, eng06-analyser) are therefore graded
`rejected` by infrastructure refusal, not by model failure. The other twelve are valid:
num-half-even 3/4, serialize-contract 4/4, longctx-retrieval 4/4.

The hidden suites were restored per the documented procedure in `eng/HIDDEN-SUITES.sha256`
and all 11 files verified `OK`; both graders were then smoke-tested against their reference
solutions (ENG05 28/28, ENG06 11/11) before the arm was re-run as exp-31-…T… (valid).

Do not pool this record with valid arms.

## basalt-* arms from 08:40–08:47 UTC — grading invalid (same missing hidden suites)

`basalt-high-b16384-…034007`, `basalt-xhigh-b16384-…034321`, `basalt-high-b8192-…034451`,
`basalt-xhigh-b8192-…034723` were executed before the hidden suites were restored, so their
ENG05/ENG06 rows carry `REFUSED: hidden suite not pinned` — an infrastructure refusal, not a model
result. The model outputs are still useful as a determinism check: for identical (task, seed) the
text_sha256 values are byte-identical across runs, so the re-run compare is valid at the output
level. Superseded by `basalt-high-b16384-r24` (valid, 16/24) and the re-run xhigh/8192 arms.

## probe-basalt-xhigh-b16384-eng06 — invalid (pre-restore probe)

Single-attempt Basalt probe run before the hidden suites were restored; its ENG06 row carries the
missing-suite refusal. Superseded by `basalt-xhigh-b16384-r24`.
