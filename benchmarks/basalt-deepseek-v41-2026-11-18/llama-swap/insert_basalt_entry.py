#!/usr/bin/env python3
"""Insert the basalt-deepseek-v41 entry into a Llama Swap config, validating before any write.

Usage: python3 -I insert_basalt_entry.py SRC OUT

Contract:
- SRC is parsed (duplicate keys rejected) and validated before anything is written.
- OUT must be a different file from SRC; in-place edits are refused.
- If SRC already holds an identical basalt-deepseek-v41 entry, OUT gets SRC's bytes
  unchanged (idempotent no-op). A conflicting existing entry is refused.
- The candidate output is re-parsed and compared with SRC: every other top-level key
  and every existing model definition must be equal in full, and only the alias may be added.
- OUT is written atomically (temp file + rename) only after all checks pass, so a
  failed run leaves an existing OUT untouched.
Exit codes: 0 written or no-op, 2 refused/invalid input.
"""
import os, sys, tempfile
import yaml

ALIAS = "basalt-deepseek-v41"

BLOCK = """  # BASALT DeepSeek-V4.1-Flash UD-IQ1_M - cmd-managed under the BASALT GPU lease wrapper (2026-11-18)
  "basalt-deepseek-v41":
    name: "DeepSeek-V4.1-Flash UD-IQ1_M (BASALT)"
    description: "BASALT v0.4.1 dual RTX 5090, ctx 131072, parallel 1, kv fp8; launched via lease_guard_v2 (--gpus 0,1)"
    cmd: "/home/joe/.local/state/inference-research/p7-19-2026-11-11/dashboard/bin/lease_guard_v2.sh --gpus 0,1 /home/joe/models/basalt/engine/basalt-v0.4.1-linux-x64/bin/basalt serve --config /home/joe/models/basalt/config/basalt_config.json --port ${PORT} --host 127.0.0.1"
    proxy: http://127.0.0.1:${PORT}
    checkEndpoint: /health
    ttl: 0
    unloadTimeout: 15
"""


class InsertError(Exception):
    pass


class _UniqueKeyLoader(yaml.SafeLoader):
    pass


def _construct_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise InsertError("duplicate key %r at line %d" % (key, key_node.start_mark.line + 1))
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def parse(text, what):
    try:
        doc = yaml.load(text, Loader=_UniqueKeyLoader)
    except InsertError as e:
        raise InsertError("%s: %s" % (what, e))
    except yaml.YAMLError as e:
        raise InsertError("%s: invalid YAML: %s" % (what, e))
    if not isinstance(doc, dict) or not isinstance(doc.get("models"), dict):
        raise InsertError("%s: top level must be a mapping with a 'models' mapping" % what)
    return doc


def expected_entry():
    return parse("models:\n" + BLOCK, "embedded block")["models"][ALIAS]


def build(src_text):
    """Return (out_text, status) where status is 'inserted' or 'noop'. Raises InsertError."""
    old = parse(src_text, "source")
    entry = expected_entry()
    if ALIAS in old["models"]:
        if old["models"][ALIAS] == entry:
            return src_text, "noop"
        raise InsertError("source already has a different %r definition; refusing to overwrite" % ALIAS)

    lines = src_text.split("\n")
    anchors = [i for i, l in enumerate(lines) if l.rstrip() == "models:"]
    if len(anchors) != 1:
        raise InsertError("expected exactly one top-level 'models:' line, found %d" % len(anchors))
    i = anchors[0] + 1
    lines[i:i] = BLOCK.split("\n")[:-1] + [""]
    out_text = "\n".join(lines)

    new = parse(out_text, "candidate output")
    if set(new) != set(old) or any(new[k] != old[k] for k in old if k != "models"):
        raise InsertError("top-level keys outside 'models' changed")
    if set(new["models"]) != set(old["models"]) | {ALIAS}:
        raise InsertError("model set changed beyond adding %r" % ALIAS)
    changed = sorted(k for k in old["models"] if new["models"][k] != old["models"][k])
    if changed:
        raise InsertError("existing model definitions changed: %s" % changed)
    if new["models"][ALIAS] != entry:
        raise InsertError("inserted entry does not parse to the expected definition")
    return out_text, "inserted"


def _same_file(a, b):
    if os.path.realpath(a) == os.path.realpath(b):
        return True
    try:
        return os.path.samefile(a, b)
    except FileNotFoundError:
        return False


def run(src, out):
    if _same_file(src, out):
        raise InsertError("in-place edit refused: SRC and OUT are the same file")
    with open(src, encoding="utf-8") as f:
        src_text = f.read()
    out_text, status = build(src_text)
    d = os.path.dirname(os.path.abspath(out))
    fd, tmp = tempfile.mkstemp(prefix=".insert_basalt.", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(out_text)
        os.replace(tmp, out)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    old_n = len(parse(src_text, "source")["models"])
    new_n = len(parse(out_text, "output")["models"])
    return status, old_n, new_n


def main(argv):
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    try:
        status, old_n, new_n = run(argv[1], argv[2])
    except (InsertError, OSError) as e:
        print("REFUSED: %s (nothing written)" % e, file=sys.stderr)
        return 2
    print("%s: models old=%d new=%d alias=%s" % (status, old_n, new_n, ALIAS))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
