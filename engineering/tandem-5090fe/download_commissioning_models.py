#!/usr/bin/env python3
"""Resume the pinned downloads recovered from owner commissioning records."""

import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


BASALT = (
    (
        "Qwen3.8-FN-UD-IQ4_XS.basalt",
        97645345884,
        "e277c4326319f578b4095aecef2eb3c18efa58e01d7249af63570835ba8a9850",
    ),
    (
        "Qwen3.8-FN-UD-Q4_K_XL.basalt",
        115307561176,
        "1e33bd4837ec26f5771509e3f8e2ab911af4562264e6fb8e0993d6711da00c01",
    ),
)
SIGNAL = (
    (
        "AP-IQ4_XS/Signal-3.8-Flash-Next-AP-IQ4_XS.gguf",
        90447294816,
        "7fadb6b29035377204aed0d0085d3f58cc65fc7b4c3aa79f8f3f84fdfc304529",
    ),
    (
        "mmproj-F16.gguf",
        904004128,
        "f456cd796fdbdef0cadb22710b54e0071b6cdf22c07963365baa898267aec517",
    ),
)
RELEASES = {
    "basalt": (
        "jesdga/Qwen3.8-Flash-Next-Basalt",
        "ba4f945556ceab750076bdbea8b1b3a7b8bf34a8",
        BASALT,
    ),
    "signal": (
        "agentionai/Signal-3.8-Flash-Next-GGUF",
        "c01924df1459d6c201fd6d61560432712448f6a6",
        SIGNAL,
    ),
}


def verify(path, size, expected):
    if path.stat().st_size != size:
        raise ValueError(f"Unexpected size for {path}")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Hash mismatch for {path}, retained for inspection: {actual}")


def download_pack(directory, repo, revision, pack):
    name, size, digest = pack
    final = directory / Path(name).name
    partial = final.with_name(final.name + ".partial")
    if final.exists():
        verify(final, size, digest)
    else:
        print(f"Downloading {name}", flush=True)
        if not partial.exists() or partial.stat().st_size < size:
            subprocess.run(
                [
                    "curl", "--fail", "--location", "--silent", "--show-error",
                    "--retry", "3", "--connect-timeout", "20", "--speed-limit",
                    "1024", "--speed-time", "120", "--continue-at", "-",
                    "--output", str(partial),
                    f"https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true",
                ],
                check=True,
            )
        verify(partial, size, digest)
        partial.rename(final)
    receipt = {"repo": repo, "revision": revision, "file": name, "bytes": size, "sha256": digest}
    print(json.dumps(receipt), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", choices=RELEASES)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--expected-mount", type=Path)
    args = parser.parse_args()
    directory = args.directory.resolve()
    if args.expected_mount:
        mount = args.expected_mount.resolve()
        if not mount.is_mount() or not directory.is_relative_to(mount):
            raise RuntimeError(f"Expected mounted destination {mount} for {directory}")
    directory.mkdir(parents=True, exist_ok=True)
    if args.expected_mount and directory.stat().st_dev != mount.stat().st_dev:
        raise RuntimeError(f"{directory} is on a different filesystem from {mount}")
    repo, revision, packs = RELEASES[args.release]
    with (directory / ".download.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        remaining = 0
        for name, size, _ in packs:
            final = directory / Path(name).name
            partial = final.with_name(final.name + ".partial")
            existing = final if final.exists() else partial
            downloaded = existing.stat().st_size if existing.exists() else 0
            if downloaded > size or (existing == final and downloaded != size):
                raise ValueError(f"Unexpected existing weight size: {existing}")
            remaining += size - downloaded
        headroom = 60 * 1024**3 if directory.stat().st_dev == Path("/").stat().st_dev else 0
        if shutil.disk_usage(directory).free < remaining + headroom:
            raise RuntimeError(f"Need {remaining} bytes for remaining packs plus {headroom} bytes of headroom")
        for pack in packs:
            download_pack(directory, repo, revision, pack)


if __name__ == "__main__":
    main()
