"""Verify upstream existence and exact revision for adapter candidates (registry §2 / EXP-01..12).

Nothing here is a download: it only confirms that a repository exists, at which revision, so a card
is not dispatched against a stale or vanished source.
"""
import json
import urllib.request

REPOS = [
    ("EXP-01", "jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA"),
    ("EXP-03", "ISTA-DASLab/KVLink-Glue-DPO-v4"),
    ("EXP-04", "harness-hub/Qwen4-35B-A3B-hermes-adapted-xhigh-preview"),
    ("EXP-10", "harness-hub/Qwen4-35B-A3B-pi-adapted-xhigh-preview"),
    ("EXP-12", "RadixArk/Qwen4-35B-A3B-Dflash2"),
    ("base", "Qwen/Qwen4-35B-A3B"),
    ("quant", "ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF"),
]

for exp, repo in REPOS:
    url = f"https://huggingface.co/api/models/{repo}"
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            d = json.load(r)
    except Exception as e:
        print(f"  {exp:7} {repo:55} UNAVAILABLE ({type(e).__name__})")
        continue
    if "error" in d:
        print(f"  {exp:7} {repo:55} MISSING: {d['error']}")
        continue
    sha = d.get("sha") or "?"
    mod = (d.get("lastModified") or "?")[:10]
    dl = d.get("downloads", 0)
    gated = d.get("gated", False)
    print(f"  {exp:7} {repo:55} rev={sha[:12]} mod={mod} dl={dl} gated={gated}")
