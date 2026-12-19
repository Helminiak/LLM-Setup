"""Separate pinned model identity from independently tested runtime qualification."""

def classify_qualification(candidate, receipt, required_cases):
    def _is_hex(value, length):
        return (
            isinstance(value, str)
            and len(value) == length
            and all(c in "0123456789abcdef" for c in value)
        )

    def _is_positive_plain_int(value):
        return isinstance(value, int) and not isinstance(value, bool) and value > 0

    if not isinstance(candidate, dict):
        return "UNPINNED"
    if not _is_hex(candidate.get("revision"), 40):
        return "UNPINNED"
    if not _is_hex(candidate.get("base_revision"), 40):
        return "UNPINNED"
    if not _is_hex(candidate.get("artifact_sha256"), 64):
        return "UNPINNED"
    runtime = candidate.get("runtime")
    if not isinstance(runtime, str) or not runtime.strip():
        return "UNPINNED"

    if not _is_positive_plain_int(required_cases):
        return "NOT_QUALIFIED"

    if receipt is None:
        return "IDENTITY_ONLY"

    if not isinstance(receipt, dict):
        return "MISMATCH"

    if receipt.get("revision") != candidate.get("revision"):
        return "MISMATCH"
    if receipt.get("base_revision") != candidate.get("base_revision"):
        return "MISMATCH"
    if receipt.get("artifact_sha256") != candidate.get("artifact_sha256"):
        return "MISMATCH"
    if receipt.get("runtime") != candidate.get("runtime"):
        return "MISMATCH"

    if receipt.get("status") != "PASS":
        return "NOT_QUALIFIED"

    suite_id = receipt.get("suite_id")
    if not isinstance(suite_id, str) or not suite_id.strip():
        return "NOT_QUALIFIED"

    attempted = receipt.get("attempted")
    accepted = receipt.get("accepted")
    if not _is_positive_plain_int(attempted) or not _is_positive_plain_int(accepted):
        return "NOT_QUALIFIED"
    if attempted != required_cases or accepted != required_cases:
        return "NOT_QUALIFIED"

    return "SCREENED_PASS_REVIEW_REQUIRED"
