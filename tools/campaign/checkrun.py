#!/usr/bin/env python3
"""Resolve and run a suite task's check command in exactly one place.

The frozen suite used to hardcode `/home/joe/LLM-Setup/tools/campaign/checks/<grader>.py` in every
check command, so a corrected grader in any other checkout was never the grader that ran, and the
suite could not run outside the clone it was written in. Both the runner and the suite validator now
go through here, so what the validator proves is what a re-measurement executes.
"""
import os
import re
import subprocess


def campaign_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def checks_dir():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")


def check_env(extra=None):
    """Environment for a check command: the checkout's own checks dir, and a work root."""
    env = dict(os.environ)
    env.setdefault("CAMPAIGN_CHECKS", checks_dir())
    env.setdefault("CAMPAIGN_ROOT", campaign_root())
    env.setdefault("CAMPAIGN_WORKDIR", os.path.join(env.get("TMPDIR") or "/tmp", "campaign"))
    if extra:
        env.update(extra)
    return env


_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def expand(value, env):
    """Expand ${VAR} from the env mapping handed in, never from the parent process.

    os.path.expandvars reads the live process environment, which made a relocated-environment test
    pass while the check wrote to a literal '${CAMPAIGN_WORKDIR}/...' directory inside the checkout.
    An unresolved variable is an error, not a directory name.
    """
    def sub(m):
        name = m.group(1)
        if name not in env or not env[name]:
            raise UnresolvedPath(f"{name} is not set; run this through tools/campaign/runner.py "
                                 f"or pass it explicitly")
        return env[name]
    return _VAR.sub(sub, value)


class UnresolvedPath(RuntimeError):
    pass


def resolve_workdir(chk, env):
    """Expand ${VAR} in a check's workdir against `env`; the runner overrides it per arm anyway."""
    return expand(chk.get("workdir") or "${CAMPAIGN_WORKDIR}", env)


def run_check(chk, text=None, env=None, workdir=None):
    """Run one check. Returns (CompletedProcess, workdir used)."""
    env = env or check_env()
    wd = workdir or resolve_workdir(chk, env)
    os.makedirs(wd, exist_ok=True)
    if text is not None and "write" in chk:
        with open(os.path.join(wd, chk["write"]["path"]), "w") as f:
            f.write(text)
    p = subprocess.run(chk["cmd"], shell=True, cwd=wd, capture_output=True, text=True,
                       env=env, timeout=chk.get("timeout", 300))
    return p, wd
