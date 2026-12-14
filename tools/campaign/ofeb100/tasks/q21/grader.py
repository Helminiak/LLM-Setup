from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ofeb_harness import run_cases


EXPECTED = {
    "randomized_interval_excludes_zero": {"judgement":"SUPPORTS_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":[]},
    "uncertainty_boundary_crosses_zero": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":1,"interval_ticks":[0,2],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO"]},
    "observational_association_only": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"ASSOCIATION_ONLY","estimate_ticks":4,"interval_ticks":[2,6],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["OBSERVATIONAL_DESIGN"]},
    "screen_underpowered": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":5,"interval_ticks":[1,9],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["DEFINITIONS_NOT_FROZEN","TOO_FEW_EVENTS","TOO_FEW_SESSIONS","SIGN_CONSISTENCY_BELOW_70_PERCENT","LOSO_NOT_POSITIVE"]},
    "multiple_testing_unadjusted": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["MULTIPLE_TESTING_NOT_CORRECTED"]},
    "sign_consistency_exact_70_percent": {"judgement":"SUPPORTS_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":2,"interval_ticks":[1,4],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":[]},
    "sign_consistency_below_70_percent": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":3,"interval_ticks":[1,5],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["SIGN_CONSISTENCY_BELOW_70_PERCENT"]},
    "estimate_zero_randomized": {"judgement":"DOES_NOT_SUPPORT_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":0,"interval_ticks":[-1,1],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO"]},
    "estimate_negative_randomized": {"judgement":"DOES_NOT_SUPPORT_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":-3,"interval_ticks":[-5,-1],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":[]},
    "interval_high_endpoint_zero": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":2,"interval_ticks":[-2,0],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO"]},
    "interval_straddles_zero": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":4,"interval_ticks":[-3,4],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO"]},
    "multiple_testing_at_two_unadjusted": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":2,"interval_ticks":[1,3],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["MULTIPLE_TESTING_NOT_CORRECTED"]},
    "multiple_testing_at_two_adjusted": {"judgement":"SUPPORTS_CONCLUSION","identification":"CAUSAL_ESTIMAND","estimate_ticks":3,"interval_ticks":[2,6],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":[]},
    "stale_data_fails_safe": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":5,"interval_ticks":[2,8],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["STALE_OR_UNKNOWN_DATA"]},
    "unknown_data_fails_safe": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":4,"interval_ticks":[1,6],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_EXCLUDES_ZERO","limitations":["STALE_OR_UNKNOWN_DATA"]},
    "failed_screen_precedes_negative_observational": {"judgement":"INSUFFICIENT_EVIDENCE","identification":"UNIDENTIFIED","estimate_ticks":-2,"interval_ticks":[-4,1],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["TOO_FEW_EVENTS","TOO_FEW_SESSIONS","CI_CROSSES_ZERO","OBSERVATIONAL_DESIGN"]},
    "observational_crosses_zero_association": {"judgement":"COEXISTS_WITH_CONCLUSION","identification":"ASSOCIATION_ONLY","estimate_ticks":2,"interval_ticks":[-1,3],"interval_encoding":"INCLUSIVE_INTEGER_TICKS","uncertainty":"CI_CROSSES_ZERO","limitations":["CI_CROSSES_ZERO","OBSERVATIONAL_DESIGN"]}
}


if __name__ == "__main__":
    run_cases(__file__, EXPECTED, "audit")
