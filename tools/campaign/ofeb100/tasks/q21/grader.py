from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "randomized_interval_excludes_zero": {"judgement":"SUPPORTS_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":[]},
    "uncertainty_boundary_crosses_zero": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":1,"interval_ticks":[0,2],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO"]},
    "observational_association_only": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"ASSOCIATION_ONLY","estimate_ticks":4,"interval_ticks":[2,6],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["OBSERVATIONAL_DESIGN"]},
    "screen_underpowered": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":5,"interval_ticks":[1,9],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["DEFINITIONS_NOT_FROZEN","TOO_FEW_EVENTS","TOO_FEW_SESSIONS","SIGN_CONSISTENCY_BELOW_70_PERCENT","LOSO_NOT_POSITIVE"]},
    "multiple_testing_unadjusted": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["MULTIPLE_TESTING_NOT_CORRECTED"]}
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "audit")
