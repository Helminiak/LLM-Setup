#!/usr/bin/env python3
"""Deterministic daily frontier watch. No model calls.

Reads registry/frontier-watch.json, checks the tracked upstream revision for each entry against the
last-seen state, prints only changes (plus one summary line), and appends changes to a JSONL log.

Usage: frontier_watch.py [--registry PATH] [--state PATH]
Exit code is 0 even when upstream lookups fail; failures are printed and recorded.
"""
import argparse
import json
import os
import time
import urllib.request

DEFAULT_REGISTRY = os.path.join(os.path.dirname(__file__), "..", "registry", "frontier-watch.json")
DEFAULT_STATE = os.path.expanduser(
    "~/.hermes/profiles/hermes-supervisor/state/frontier-watch-state.json"
)


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "hermes-frontier-watch"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def observed(entry):
    kind = entry["kind"]
    if kind == "github-releases":
        releases = get_json("https://api.github.com/repos/%s/releases?per_page=10" % entry["repo"])
        for rel in releases:
            if not rel.get("draft") and not rel.get("prerelease"):
                return rel.get("tag_name"), rel.get("published_at")
        return None, None
    if kind == "hf-model":
        data = get_json("https://huggingface.co/api/models/%s" % entry["repo"])
        return data.get("sha"), data.get("lastModified")
    raise ValueError("unknown kind: %s" % kind)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", default=DEFAULT_REGISTRY)
    ap.add_argument("--state", default=DEFAULT_STATE)
    args = ap.parse_args()

    registry = json.load(open(args.registry))
    state = {}
    if os.path.exists(args.state):
        try:
            state = json.load(open(args.state))
        except ValueError:
            state = {}

    today = time.strftime("%Y-%m-%d")
    changes = []
    errors = []
    for entry in registry["entries"]:
        last = state.get(entry["id"], {}).get("observed") or entry.get("pinned")
        try:
            now, stamp = observed(entry)
        except Exception as exc:  # network or schema failure
            errors.append("%s: %s" % (entry["id"], exc))
            continue
        state[entry["id"]] = {"observed": now, "checked": today, "upstream_time": stamp,
                              "pinned": entry.get("pinned")}
        if now and now != last:
            changes.append({"date": today, "id": entry["id"], "repo": entry["repo"],
                            "was": last, "now": now, "upstream_time": stamp,
                            "note": entry.get("note", "")})

    os.makedirs(os.path.dirname(args.state), exist_ok=True)
    json.dump(state, open(args.state, "w"), indent=1, sort_keys=True)
    if changes:
        log = os.path.join(os.path.dirname(args.state), "frontier-watch.jsonl")
        with open(log, "a") as fh:
            for row in changes:
                fh.write(json.dumps(row, sort_keys=True) + "\n")
        for row in changes:
            print("CHANGED %s %s: %s -> %s" % (row["id"], row["repo"], row["was"], row["now"]))
    print("frontier-watch %s: %d entries, %d changed, %d errors"
          % (today, len(registry["entries"]), len(changes), len(errors)))
    for err in errors:
        print("ERROR " + err)


if __name__ == "__main__":
    main()
