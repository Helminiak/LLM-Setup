"""Campaign locations shared by builders, runners and resource tools.

CAMPAIGN_ROOT selects repository inputs/outputs, as in the selftests. External
artifacts stay configurable; generated specs carry variable references, not the
builder's resolved deployment paths. Grader identity remains owned by checkrun.
"""
import os
from pathlib import Path
import tempfile

ROOT = Path(os.environ.get("CAMPAIGN_ROOT") or Path(__file__).resolve().parents[2]).resolve()


def location(name, default):
    value = Path(os.environ.get(name) or default).expanduser()
    return str((value if value.is_absolute() else ROOT / value).resolve())


RESULTS = location("CAMPAIGN_RESULTS", ROOT / "results/dual-gpu-ab-2026-12-07")
BASE = location("CAMPAIGN_BASE", ROOT / "configs/baselines/BASE-GSQ-001")
STATE = location("CAMPAIGN_STATE", Path(RESULTS) / "experiments")
QWENGUARD_STATE = location("CAMPAIGN_QWENGUARD_STATE",
                           Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
                           / "qwenguard")
LOCK = location("CAMPAIGN_LOCK", Path(QWENGUARD_STATE) / "qualification.lock")
GUARD = location("CAMPAIGN_GUARD", Path(BASE) / "handover-guard.sh")
MODELS = location("CAMPAIGN_MODELS", Path.home() / "models")
BINARY = location("CAMPAIGN_BINARY", Path.home() / ".local/bin/llama-server")
WORKDIR = location("CAMPAIGN_WORKDIR", Path(tempfile.gettempdir()) / "campaign")
RUNS = location("CAMPAIGN_RUNS", Path(WORKDIR) / "runs")


def runtime_env():
    return {"CAMPAIGN_ROOT": str(ROOT), "CAMPAIGN_MODELS": MODELS,
            "CAMPAIGN_BINARY": BINARY, "CAMPAIGN_WORKDIR": WORKDIR,
            "CAMPAIGN_QWENGUARD_STATE": QWENGUARD_STATE}
