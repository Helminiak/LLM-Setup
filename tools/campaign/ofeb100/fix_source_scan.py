#!/usr/bin/env python3
"""Replace the substring scan that rejects correct candidate code.

Ten graders decided an artefact attempted forbidden I/O by searching the raw source text for tokens such as
"open(". A comment or a string literal containing that text therefore failed a correct implementation -- one
challenger's module was rejected because a comment read `is_thesis_open()`. The scan now inspects the parsed
module instead: real calls, real imports, real attribute access. Comments and string literals are ignored by
construction.

Usage: python3 fix_source_scan.py [--check]
"""
import glob
import os
import sys

TASKS = "/home/joe/LLM-Setup/tools/campaign/ofeb100/tasks"

OLD = '''    bad = ("open(", "sock" + "et", "url" + "lib", "request" + "s", "sub" + "process", "os." + "environ", "os." + "getenv", "path" + "lib")
    if any(x in matches[0] for x in bad):
        raise ValueError("artifact attempts forbidden I/O")
    return matches[0]'''

NEW = '''    _reject_forbidden_io(matches[0])
    return matches[0]


FORBIDDEN_CALLS = {"open", "eval", "exec", "compile", "__import__", "input", "breakpoint"}
FORBIDDEN_ATTRS = {"socket", "subprocess", "urllib", "requests", "pathlib", "shutil", "http", "ftplib", "ctypes"}
FORBIDDEN_OS = {"environ", "getenv", "system", "popen", "remove", "unlink", "rmdir", "rename", "spawn"}


def _reject_forbidden_io(code):
    """Inspect the parsed module, not the raw text: a comment or a string mentioning open( is not a call."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        raise ValueError("artifact is not valid python")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
            raise ValueError("artifact attempts forbidden I/O: call to %s" % node.func.id)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else \\
                    [(node.module or "").split(".")[0]]
            for name in names:
                if name in FORBIDDEN_ATTRS or name == "os":
                    raise ValueError("artifact attempts forbidden I/O: import %s" % name)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id == "os" and node.attr in FORBIDDEN_OS:
                raise ValueError("artifact attempts forbidden I/O: os.%s" % node.attr)
            if node.value.id in FORBIDDEN_ATTRS:
                raise ValueError("artifact attempts forbidden I/O: %s.%s" % (node.value.id, node.attr))'''


def main():
    check = "--check" in sys.argv
    changed = []
    for path in sorted(glob.glob(os.path.join(TASKS, "q*/grader.py"))):
        src = open(path).read()
        if OLD not in src or "_reject_forbidden_io" in src:
            continue
        changed.append(os.path.basename(os.path.dirname(path)))
        if not check:
            open(path, "w").write(src.replace(OLD, NEW))
    print(("would patch: " if check else "patched: ") + " ".join(changed) + " (%d)" % len(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
