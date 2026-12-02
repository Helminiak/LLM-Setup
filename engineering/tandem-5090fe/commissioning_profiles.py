"""Build isolated 128K launch arguments for the local commissioning profiles."""

from pathlib import Path
import shlex


CONTEXT_TOKENS = 131072
LEASE_GUARD = (
    "/home/joe/.local/state/inference-research/p7-19-2026-11-11/"
    "dashboard/bin/lease_guard.sh"
)
LLAMA_SWAP_CONFIG = Path("/home/joe/.config/llama-swap/config.yaml")
BASALT_ENGINE = "/home/joe/models/basalt/engine/basalt-v0.4.1-linux-x64/bin/basalt"
BASALT_PACK_DIR = Path("/home/joe/models/commissioning/basalt")
DEEPSEEK_PROJECTOR = (
    "/home/joe/models/tandem/deepseek-v41-flash-iq2-xxs/"
    "mmproj-DeepSeek-V4.1-Flash-1017-BF16.gguf"
)

CHAMPION_PROFILES = {
    "gsq-coder": "ready-gsq-coder",
    "gyro-l-abl": "ready-gyro-l-abl",
}
BASALT_PACKS = {
    "basalt-iq4-xs": "Qwen3.8-FN-UD-IQ4_XS.basalt",
    "basalt-q4-k-xl": "Qwen3.8-FN-UD-Q4_K_XL.basalt",
}
ROLES = (*CHAMPION_PROFILES, "deepseek", *BASALT_PACKS)


def model_alias(role):
    if role not in ROLES:
        raise ValueError(f"Unknown commissioning role: {role}")
    return f"commissioning-{role}-128k"


def _option_index(argv, name):
    positions = [index for index, value in enumerate(argv) if value == name]
    if len(positions) != 1 or positions[0] == len(argv) - 1:
        raise ValueError(f"Expected exactly one {name} with a value in the live champion command")
    return positions[0] + 1


def _champion_argv(role, port, alias, env):
    import yaml

    profile = yaml.safe_load(LLAMA_SWAP_CONFIG.read_text())["models"][CHAMPION_PROFILES[role]]
    argv = shlex.split(profile["cmd"])
    if not argv or argv[0] != LEASE_GUARD or argv.count(LEASE_GUARD) != 1:
        raise ValueError("The live champion command must use the existing lease guard exactly once")
    if argv[_option_index(argv, "--host")] != "127.0.0.1":
        raise ValueError("The live champion command must bind to loopback")
    argv[_option_index(argv, "--ctx-size")] = str(CONTEXT_TOKENS)
    argv[_option_index(argv, "--port")] = str(port)
    argv[_option_index(argv, "--alias")] = alias
    for assignment in profile.get("env", []):
        name, separator, value = assignment.partition("=")
        if not separator or not name:
            raise ValueError("Expected KEY=value in the live champion environment")
        env[name] = value
    return argv


def launch_profile(role, port):
    """Return a launch argv and only the model-specific environment overrides."""
    alias = model_alias(role)
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("The isolated port must be an integer from 1024 through 65535")
    env = {}
    if role in CHAMPION_PROFILES:
        argv = _champion_argv(role, port, alias, env)
    elif role == "deepseek":
        # This launcher already owns the guard and pins the 24 GiB baseline.
        argv = [
            str(Path(__file__).with_name("run_long_context.sh").resolve()),
            str(port), str(CONTEXT_TOKENS), alias, DEEPSEEK_PROJECTOR,
        ]
    else:
        # Flash-Next defaults to native expert routing with no dropped prompt rows.
        argv = [
            LEASE_GUARD, BASALT_ENGINE, "serve",
            "--model", str(BASALT_PACK_DIR / BASALT_PACKS[role]),
            "--alias", alias,
            "--gpu", "0,1", "--host", "127.0.0.1", "--port", str(port),
            "--parallel", "1", "--max-context", str(CONTEXT_TOKENS),
            "--kv", "fp16", "--vision", "dynamic", "--ram-reserve-mib", "8192",
            "--spec", "0", "--no-prompt-skip", "--prompt-cache", "0",
        ]
    return argv, env
