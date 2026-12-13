"""Untrusted side of OFEB. Receives source and inputs only. Never emits a verdict."""
import builtins
import contextlib
import json
import os
import resource
import sys
from types import ModuleType


def native(value):
    # Do not coerce tuples, non-string keys, NaNs or arbitrary objects via JSON.
    if type(value) is dict:
        return all(type(k) is str and native(v) for k, v in value.items())
    if type(value) is list:
        return all(native(v) for v in value)
    return type(value) in (str, int, bool, type(None))


def candidate(source, entry, imports, violations):
    # These are task rules for ordinary submissions. Isolation is provided by bwrap.
    def deny():
        violations.append(True)
        raise PermissionError("prohibited operation")

    def permitted(name, globals=None, locals=None, fromlist=(), level=0):
        if level or (imports is not None and name.split(".")[0] not in imports
                     and name != "__future__"):
            deny()
        return builtins.__import__(name, globals, locals, fromlist, level)

    def audit(event, args):
        if event.startswith(("socket.", "subprocess.", "ctypes.", "os.exec", "os.fork",
                             "os.spawn", "os.system", "os.posix_spawn")):
            deny()
        if event in ("open", "os.listdir", "os.scandir"):
            # Permit normal Python library loading, including lazy imports.
            caller = sys._getframe(1).f_globals.get("__name__")
            if caller not in ("_frozen_importlib_external", "importlib._bootstrap_external"):
                deny()

    module = ModuleType("candidate")
    module.__file__ = "candidate.py"
    module.__builtins__ = dict(vars(builtins), __import__=permitted)
    sys.modules[module.__name__] = module  # annotations and dataclasses resolve their module
    sys.addaudithook(audit)
    exec(compile(source, module.__file__, "exec"), vars(module))
    return getattr(module, entry)


def main():
    for kind, size in ((resource.RLIMIT_AS, 256 << 20), (resource.RLIMIT_CPU, 6),
                       (resource.RLIMIT_FSIZE, 4 << 20), (resource.RLIMIT_NOFILE, 32),
                       (resource.RLIMIT_CORE, 0), (resource.RLIMIT_NPROC, 0)):
        resource.setrlimit(kind, (size, size))
    os.environ.clear()
    source, entry, imports = json.loads(sys.stdin.readline())
    channel = sys.stdout
    print("READY", file=channel, flush=True)
    violations = []
    with contextlib.redirect_stdout(sys.stderr):  # stderr is DEVNULL
        try:
            fn = candidate(source, entry, imports, violations)
            print("LOADED", file=channel, flush=True)
            for line in sys.stdin:
                result = fn(json.loads(line))
                if not native(result) or violations:
                    raise ValueError("non-contract result")
                # Snapshot before the next call can mutate a shared returned object.
                print(json.dumps(result, allow_nan=False), file=channel, flush=True)
        except BaseException as exc:
            reason = "policy" if violations else type(exc).__name__
            print("ERROR", reason, file=channel, flush=True)
            return 1
    print("DONE", file=channel, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
