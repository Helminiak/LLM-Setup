"""Candidate subprocess: stdlib audit restrictions and bounded resources.

This is not an OS isolation qualification. The trusted grader owns the oracle
and the grade envelope; this worker only returns snapshots of function results.
"""
import builtins
import contextlib
import io
import json
import resource
import sys
from types import ModuleType


def main():
    for kind, limit in ((resource.RLIMIT_CPU, 5), (resource.RLIMIT_AS, 256 << 20),
                        (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_CORE, 0),
                        (resource.RLIMIT_NPROC, 0)):
        resource.setrlimit(kind, (limit, limit))
    request = json.load(sys.stdin)
    violations = []

    def deny(*args, **kwargs):
        violations.append(True)
        raise PermissionError('prohibited operation')

    def importing(name, globals=None, locals=None, fromlist=(), level=0):
        if level or name not in {'math', 'collections', 'itertools', 'functools', 'bisect', 'heapq'}:
            return deny()
        return builtins.__import__(name, globals, locals, fromlist, level)

    def audit(event, args):
        if event in {'open', 'os.listdir', 'os.scandir'} or event.startswith(
                ('socket.', 'subprocess.', 'ctypes.', 'os.exec', 'os.fork', 'os.spawn', 'os.system')):
            deny()

    def native(x):
        if type(x) is dict:
            return all(type(k) is str and native(v) for k, v in x.items())
        if type(x) is list:
            return all(native(v) for v in x)
        return type(x) in (str, int, type(None))

    # Preload supported libraries before the audit hook, so imports do not need I/O.
    import math, collections, itertools, functools, bisect, heapq
    namespace = ModuleType('candidate')
    namespace.__builtins__ = dict(vars(builtins), __import__=importing, open=deny, input=deny, print=deny)
    sys.modules['candidate'] = namespace
    sys.addaudithook(audit)
    results = []
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        try:
            exec(compile(request['source'], 'candidate.py', 'exec'), vars(namespace))
            fn = namespace.solve
            for payload in request['inputs']:
                # Each call gets a fresh decoded input, in one persistent module.
                actual = fn(**payload)
                if not native(actual) or violations:
                    raise ValueError('invalid result or prohibited operation')
                results.append(json.loads(json.dumps(actual)))
        except BaseException:
            return 1
    print(json.dumps(dict(completed=True, results=results)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
