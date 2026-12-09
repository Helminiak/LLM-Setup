#!/usr/bin/env python3
"""Resolve and run a suite task's check command in exactly one place.

The frozen suite used to hardcode a deployment's absolute checks directory in every
check command, so a corrected grader in any other checkout was never the grader that ran, and the
suite could not run outside the clone it was written in. Both the runner and the suite validator now
go through here, so what the validator proves is what a re-measurement executes.

Three rounds of review attacked this module and each attack was real, so the trust model is now
stated instead of implied:

  * the grader is not a caller setting — there is no override, and a differing inherited
    CAMPAIGN_CHECKS is refused rather than used or quietly ignored;
  * the checks directory may not be a symlink, so it cannot be pointed at another worktree;
  * the command is executed as an argv list without a shell, and the interpreter is this process's
    own `sys.executable`, so `;`-appended commands, shell functions and a planted `python3` on PATH
    cannot substitute a different program;
  * the grader file must hash to the digest recorded in `tools/campaign/checks/SHA256SUMS`, which
    travels with the tree and works without git. The validator additionally checks that manifest
    against the committed blobs in HEAD, so a self-consistent edit of both is visible in review.

What this still does not do: graders run unsandboxed, and an operator who edits the suite and the
manifest and runs it has changed the experiment. Neither is a property a runner can prove about
itself; both are stated so the guarantee is not overclaimed.
"""
import hashlib
import os
import re
import shlex
import subprocess
import sys

from paths import runtime_env


def campaign_root():
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class RefusedPath(RuntimeError):
    pass


class UnresolvedPath(RuntimeError):
    pass


def _inside(path, root):
    try:
        return os.path.commonpath([os.path.realpath(path), os.path.realpath(root)]) == \
            os.path.realpath(root)
    except ValueError:
        return False


def checks_dir():
    """The one checks directory: `tools/campaign/checks` in this checkout, never a symlink."""
    canonical = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checks")
    inherited = os.environ.get("CAMPAIGN_CHECKS")
    if inherited:
        raise RefusedPath(
            f"CAMPAIGN_CHECKS is set to {inherited!r}; graders are not configurable, unset it")
    if os.path.islink(canonical):
        raise RefusedPath(f"{canonical} is a symlink; the checks directory must be real")
    return canonical


def manifest():
    """basename -> sha256 from checks/SHA256SUMS (the trust anchor that travels with the tree)."""
    path = os.path.join(checks_dir(), "SHA256SUMS")
    out = {}
    if not os.path.exists(path):
        raise RefusedPath(f"missing {path}: grader digests are unknown")
    for line in open(path):
        if line.startswith("#") or not line.strip():
            continue
        digest, name = line.split(None, 1)
        out[name.strip()] = digest
    return out


def check_env(extra=None):
    """Environment for a check command: this checkout's checks dir, and a work root.

    CAMPAIGN_WORKDIR is defaulted when absent (a run always needs somewhere to grade) but an empty
    or unresolvable value is an error, because that is how a literal '${CAMPAIGN_WORKDIR}' directory
    got created inside the checkout.
    """
    env = dict(os.environ)
    for name, value in runtime_env().items():
        env.setdefault(name, value)
    if extra:
        if "CAMPAIGN_CHECKS" in extra:
            raise RefusedPath("CAMPAIGN_CHECKS cannot be overridden: the grader is part of the "
                              "experiment, not a caller setting")
        env.update(extra)
    env.pop("CAMPAIGN_CHECKS", None)
    env["CAMPAIGN_CHECKS"] = checks_dir()
    # an inherited PYTHONPATH can run arbitrary code before the grader: a sitecustomize.py outside
    # the tree printed a marker and exited 0, which the runner reads as a PASS
    for k in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE",
              "PYTHONEXECUTABLE", "PYTHONINSPECT"):
        env.pop(k, None)
    # GIT_* variables override -C and were used to point a grader's manifest check at another repo
    for k in [k for k in env if k.startswith("GIT_")]:
        env.pop(k, None)
    env["PYTHONNOUSERSITE"] = "1"
    return env


# ${VAR}, ${VAR:-default} and ${VAR:?message} — the suite uses the :? form to fail loudly
_VAR = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*)|:\?([^}]*))?\}")


def expand(value, env):
    """Expand ${VAR} from the env mapping handed in, never from the parent process.

    os.path.expandvars reads the live process environment, which made a relocated-environment test
    pass while the check wrote to a literal '${CAMPAIGN_WORKDIR}/...' directory inside the checkout.
    An unresolved variable is an error, not a directory name.
    """
    def sub(m):
        name, default, message = m.group(1), m.group(2), m.group(3)
        if name in env and env[name]:
            return env[name]
        if default is not None:
            return default
        raise UnresolvedPath(message or f"{name} is not set; run this through "
                                        f"tools/campaign/runner.py or pass it explicitly")
    return _VAR.sub(sub, value)


def resolve_spec_paths(spec):
    """Resolve only path fields; hashes, prompts and other spec data are literal.

    Relative paths are repository-relative, including when invoked from another
    working directory. Never use this to select the canonical grader directory.
    """
    # Artifact resolution must not authenticate graders early: a refused grader
    # belongs to grade()'s infra_invalid population, not a spec-loading exception.
    env = dict(os.environ)
    for name, value in runtime_env().items():
        env.setdefault(name, value)

    def path(value):
        value = os.path.expanduser(expand(value, env))
        return os.path.normpath(value if os.path.isabs(value)
                                else os.path.join(env["CAMPAIGN_ROOT"], value))

    out = dict(spec)
    for name in ("binary", "model", "ple", "mmproj", "suite"):
        if out.get(name):
            out[name] = path(out[name])
    if out.get("adapter"):
        out["adapter"] = dict(out["adapter"], path=path(out["adapter"]["path"]))
    return out


def resolve_workdir(chk, env):
    """Expand ${VAR} in a check's workdir against `env`; the runner overrides it per arm anyway."""
    return expand(chk.get("workdir") or "${CAMPAIGN_WORKDIR}", env)


def checks_argv(chk, env):
    """The argv a check will execute, with the grader pinned to this checkout's verified file.

    Returns (argv, grader_path). Raises RefusedPath for anything that is not exactly
    `<python> <checks_dir>/<name>.py ...` with <name>.py matching its recorded digest.
    """
    argv = shlex.split(expand(chk["cmd"], env))
    if not argv:
        raise RefusedPath("empty check command")
    if os.path.basename(argv[0]).startswith("python"):
        # -I: ignore PYTHON* environment variables and user site, so nothing runs before the grader
        argv[0] = sys.executable
        argv.insert(1, "-I")
    else:
        raise RefusedPath(f"check command must run a python grader, not {argv[0]!r}")
    # the grader must be the interpreter's script operand, not an argument to an option:
    # `python3 -c "print('PASS')" .../longctx_grade.py .` named a matching grader and never ran it
    if len(argv) < 3 or argv[1] != "-I" or argv[2].startswith("-") or not argv[2].endswith(".py"):
        raise RefusedPath(f"the grader must be the interpreter's script operand, not an option: "
                          f"{chk['cmd']}")
    grader = argv[2]
    if any(a in ("-c", "-m") or a.startswith("-c") or a.startswith("-m") for a in argv[2:]):
        raise RefusedPath(f"interpreter options that change what runs are not allowed: {chk['cmd']}")
    canonical = os.path.realpath(checks_dir())
    if os.path.dirname(os.path.realpath(grader)) != canonical:
        raise RefusedPath(f"grader {grader} is not in the canonical checks directory {canonical}")
    if os.path.islink(grader):
        raise RefusedPath(f"grader {grader} is a symlink")
    name = os.path.basename(grader)
    want = manifest().get(name)
    if want is None:
        raise RefusedPath(f"{name} is not listed in checks/SHA256SUMS")
    if not os.path.isfile(grader):
        raise RefusedPath(f"grader {grader} does not exist")
    got = hashlib.sha256(open(grader, "rb").read()).hexdigest()
    if want != got:
        raise RefusedPath(f"{name} does not match its recorded digest "
                          f"(recorded {want[:12]}, actual {got[:12]})")
    return argv, grader


def run_check(chk, text=None, env=None, workdir=None):
    """Run one check. Returns (CompletedProcess, workdir used).

    Verification happens here, at execution, so the guarantee does not depend on the validator
    having been run first.
    """
    env = env or check_env()
    argv, _ = checks_argv(chk, env)
    wd = workdir or resolve_workdir(chk, env)
    os.makedirs(wd, exist_ok=True)
    if text is not None and "write" in chk:
        with open(os.path.join(wd, chk["write"]["path"]), "w") as f:
            f.write(text)
    p = subprocess.run(argv, shell=False, cwd=wd, capture_output=True, text=True,
                       env=env, timeout=chk.get("timeout", 300))
    return p, wd
