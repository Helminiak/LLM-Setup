#!/usr/bin/env python3
"""Render the abliterated GPU1 lane unit from the production lane unit.

The parent unit is authoritative. This renderer parses its ExecStart with systemd's own
quoting and continuation rules, normalises the flags whose spelling varies (-m/--model,
-a/--alias, --ple/--shard), drops every adapter flag, and asserts the two invariants the
lane depends on: the model path is this derivative, and no LoRA is loaded. It then verifies
the installed unit's argv as systemd parsed it, and rolls back if that differs.
Usage: render-gpu1-abliterated-unit.sh [--check|--install|--stdout]
"""
import pathlib, subprocess, sys

PARENT = pathlib.Path("/home/joe/.config/systemd/user/gsq-lane-gpu1-mtp002.service")
TARGET = pathlib.Path("/home/joe/.config/systemd/user/gsq-lane-gpu1-abliterated.service")
UNIT = "gsq-lane-gpu1-abliterated.service"
D = "/home/joe/models/gsq-iq3-abliterated"
REPL = {"model": D + "/Qwen4-35B-A3B-GSQ-RCO-Abliterated-IQ3_S-00001-of-00002.gguf",
        "ple": D + "/Qwen4-35B-A3B-ngram-BF16.gguf",
        "mmproj": D + "/mmproj-Qwen4-35B-A3B-BF16.gguf",
        "alias": "qwen4-35b-a3b-gsq-rco-iq3s-abliterated", "port": "18996"}
TAKES = {"-m": "model", "--model": "model", "--ple": "ple", "--shard": "ple",
         "--mmproj": "mmproj", "-a": "alias", "--alias": "alias", "--port": "port"}
ADAPTER_PREFIX = "--lora"

def is_adapter_flag(tok):
    """llama.cpp accepts --lora_scaled as --lora-scaled, so normalise before comparing."""
    return tok.replace("_", "-").startswith(ADAPTER_PREFIX) if tok.startswith("-") else False

def execstart_value(path):
    """Return the raw ExecStart value, joining systemd line continuations."""
    lines = path.read_text().splitlines()
    idx = next((k for k, l in enumerate(lines) if l.startswith("ExecStart=")), None)
    if idx is None:
        raise SystemExit("parent has no ExecStart")
    parts = [lines[idx][len("ExecStart="):]]
    k = idx + 1
    while k < len(lines):
        prev = parts[-1]
        if not prev.rstrip().endswith("\\"):
            break
        nxt = lines[k]
        if nxt.lstrip().startswith("#"):
            raise SystemExit("comment inside the parent ExecStart continuation: unsupported")
        parts[-1] = prev.rstrip()[:-1]
        parts.append(nxt)
        k += 1
    return "".join(parts)


def _escape(value, i):
    """Decode one systemd escape starting at value[i] == '\\'. Returns (chars, next_index)."""
    table = {"a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\", '"': '"', "'": "'"}
    nxt = value[i + 1] if i + 1 < len(value) else ""
    if nxt in table:
        return table[nxt], i + 2
    if nxt == "x":
        hexd = value[i + 2:i + 4]
        if len(hexd) == 2 and all(c in "0123456789abcdefABCDEF" for c in hexd):
            return chr(int(hexd, 16)), i + 4
        raise SystemExit("malformed \\x escape in parent ExecStart")
    if nxt and nxt in "01234567":
        octd = ""
        j = i + 1
        while j < len(value) and len(octd) < 3 and value[j] in "01234567":
            octd += value[j]; j += 1
        return chr(int(octd, 8)), j
    raise SystemExit("unsupported escape \\%s in parent ExecStart" % nxt)


def tokenize(value):
    """systemd-style split: whitespace separates, '..' literal, ".." with escapes, \\NNN/\\xNN."""
    toks, cur, i, quoted = [], [], 0, None
    while i < len(value):
        c = value[i]
        if c == "\\":
            ch, i = _escape(value, i); cur.append(ch); continue
        if quoted:
            if c == quoted:
                quoted = None; i += 1; continue
            cur.append(c); i += 1; continue
        if c in " \t":
            if cur: toks.append("".join(cur)); cur = []
            i += 1; continue
        if c in "\"'":
            quoted = c; i += 1; continue
        cur.append(c); i += 1
    if quoted:
        raise SystemExit("unterminated quote in parent ExecStart")
    if cur: toks.append("".join(cur))
    return toks


def transform(argv):
    out, i = [], 0
    while i < len(argv):
        a = argv[i]
        if is_adapter_flag(a):
            # every adapter flag takes a value; drop it too (unless the next token is another flag)
            i += 2 if (i + 1 < len(argv) and not argv[i + 1].startswith("-")) else 1
            continue
        if a in TAKES and i + 1 < len(argv):
            out += [a, REPL[TAKES[a]]]; i += 2; continue
        out.append(a); i += 1
    return out

def invariants(argv):
    bad = [t for t in argv if is_adapter_flag(t)]
    if bad:
        raise SystemExit("adapter flag survived rendering: %s" % bad)
    mflag = "-m" if "-m" in argv else ("--model" if "--model" in argv else None)
    model = argv[argv.index(mflag) + 1] if mflag else None
    if model != REPL["model"]:
        raise SystemExit("model path not replaced (found %r)" % (model,))
    for flag in ("--alias", "--port", "--ple", "--mmproj"):
        if flag not in argv:
            raise SystemExit("required flag %s missing from the parent command" % flag)

def render():
    argv = transform(tokenize(execstart_value(PARENT)))
    invariants(argv)
    head = f"""[Unit]
Description=Qwen4-35B-A3B GSQ-RCO IQ3_S ABLITERATED — GPU1 :{REPL['port']} (optional, not a default)
Documentation=file://{D}/INTEGRATION.md
After=network.target
# GENERATED by /home/joe/bin/render-gpu1-abliterated-unit.sh from {PARENT.name}.
# Do not hand-edit: re-render instead, so parent-lane flag changes propagate.

[Service]
Type=simple
WorkingDirectory={D}
Environment=CUDA_VISIBLE_DEVICES=1
# Parent runs MemoryMax=16G and saturated it (16G peak / 3.5G swap peak). 20G is a larger
# allowance for this lane; measured cgroup peak is 10.6-12.0 GB, so it is unused headroom.
MemoryMax=20G
ExecStartPre=/home/joe/bin/gpu1-lane-take.sh abl-optional {UNIT}
ExecStart={" ".join(argv)}
ExecStopPost=/home/joe/bin/gpu1-lane-restore.sh abl-optional {UNIT}
TimeoutStartSec=300
# Covers ExecStopPost: 120 s lock wait + 90 s VRAM wait + a 420 s restore budget.
TimeoutStopSec=900
Restart=no
"""
    return head, argv

def installed_argv():
    out = subprocess.run(["systemctl", "--user", "show", "-p", "ExecStart", "--value", UNIT],
                         capture_output=True, text=True).stdout
    marker = "argv[]="
    if marker not in out:
        return None
    body = out.split(marker, 1)[1].split(" ;", 1)[0]
    return tokenize(body)

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--stdout"
    text, argv = render()
    if mode == "--stdout":
        sys.stdout.write(text)
    elif mode == "--check":
        cur = TARGET.read_text() if TARGET.exists() else ""
        if cur != text:
            print("DRIFT: installed unit differs from the parent-derived rendering"); sys.exit(1)
        got = installed_argv()
        if got != argv:
            print("DRIFT: systemd parsed a different argv than rendered"); sys.exit(1)
        print("up to date with %s (argv verified by systemd)" % PARENT.name)
    elif mode == "--install":
        prev = TARGET.read_text() if TARGET.exists() else None
        TARGET.write_text(text)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        got = installed_argv()
        if got != argv:
            if prev is not None:
                TARGET.write_text(prev); subprocess.run(["systemctl", "--user", "daemon-reload"])
            raise SystemExit("install rejected: systemd parsed %r" % (got,))
        print("installed %s: %d tokens, argv confirmed by systemd" % (TARGET.name, len(argv)))
    else:
        raise SystemExit("usage: --check | --install | --stdout")
