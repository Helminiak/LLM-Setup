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


class RefusedPath(RuntimeError):
    pass


def _inside(path, root):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(root)]) == \
            os.path.realpath(root)
    except ValueError:
        return False


def checks_dir():
    """The checks directory to execute, with any override confined to this checkout.

    An inherited CAMPAIGN_CHECKS used to win silently: a reviewer pointed it at an alternate
    longctx_grade.py that accepted a bogus lease, and both the suite and the validator graded with
    it while reporting success. The override is still honoured (a tree may legitimately keep its
    checks elsewhere) but only inside the campaign root; anything else is refused rather than used.
    """
    default = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")
    override = os.environ.get("CAMPAIGN_CHECKS")
    if not override:
        return default
    if not _inside(override, campaign_root()):
        raise RefusedPath(f"CAMPAIGN_CHECKS={override} is outside the campaign root "
                          f"{campaign_root()}; refuse to grade with a script from outside the tree")
    return override


def check_env(extra=None):
    """Environment for a check command: this checkout's checks dir, and a work root.

    CAMPAIGN_WORKDIR is defaulted when absent (a run always needs somewhere to grade) but an empty
    or unresolvable value is an error, because that is how a literal '${CAMPAIGN_WORKDIR}' directory
    got created inside the checkout.
    """
    env = dict(os.environ)
    env.setdefault("CAMPAIGN_ROOT", campaign_root())
    env["CAMPAIGN_CHECKS"] = checks_dir()
    env.setdefault("CAMPAIGN_WORKDIR", os.path.join(env.get("TMPDIR") or "/tmp", "campaign"))
    if extra:
        if "CAMPAIGN_CHECKS" in extra:
            override = extra["CAMPAIGN_CHECKS"]
            if not _inside(override, campaign_root()):
                raise RefusedPath(f"CAMPAIGN_CHECKS={override} is outside the campaign root "
                                  f"{campaign_root()}; refuse to grade with a script from outside")
            env["CAMPAIGN_CHECKS"] = override
        env.update({k: v for k, v in extra.items() if k != "CAMPAIGN_CHECKS"})
    return env


def grader_path(chk, env):
    """The exact script a check command will execute, so identity can be asserted."""
    m = re.search(r'\$\{CAMPAIGN_CHECKS[^}]*\}/([A-Za-z0-9_.-]+\.py)', chk["cmd"])
    return os.path.join(env["CAMPAIGN_CHECKS"], m.group(1)) if m else None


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
