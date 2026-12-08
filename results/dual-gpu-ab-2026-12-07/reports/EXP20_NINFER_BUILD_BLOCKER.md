# EXP-20 NInfer — build blocker with the exact remedy (2026-12-07 20:16 ET)

Source cloned: `Neroued/ninfer` at `HEAD` (depth 1), preset `rtx5090-release` targets
`x86_64 / sm_120a`, which matches this host (compute capability 12.0, CUDA 13.4.92 at
`/usr/local/cuda-13.4`).

Configure fails on the first required dependency:

    -- NInfer target: rtx5090 (x86_64, sm_120a)
    -- Found CUDAToolkit: /usr/local/cuda-13.4 … (found version "13.4.92")
    -- Checking for module 'hwloc>=2.5'
    --   Package 'hwloc' not found
    CMake Error: The following required packages were not found:  - hwloc>=2.5

The full required set, from `cmake/Dependencies.cmake` plus the README build list, is not present on
this host:

    hwloc >= 2.5      MISSING      liburing >= 2.5    MISSING
    libcurl >= 7.85   MISSING      libjpeg (dev)      MISSING
    FFmpeg dev (libavformat, libavcodec, libavutil, libswscale)  MISSING

CMake, Ninja, pkg-config, a C++20 host compiler and the CUDA toolkit are present. There is **no
passwordless sudo** on this host (`sudo -n` requires interactive authentication), so this campaign
cannot install them; every apt candidate exists, so it is one command once authorised:

    sudo apt-get install -y libhwloc-dev liburing-dev libcurl4-openssl-dev libjpeg-dev \
                            libavformat-dev libavcodec-dev libavutil-dev libswscale-dev

then

    cd /home/joe/src/ninfer
    PATH=/usr/local/cuda-13.4/bin:$PATH cmake --preset rtx5090-release
    PATH=/usr/local/cuda-13.4/bin:$PATH cmake --build build/rtx5090-release -j

Nothing else blocks EXP-20: the runtime advertises OpenAI- and Anthropic-compatible APIs with tools,
vision, MTP/DFlash2 and FP8 KV, and the artifact publishes a manifest with a sha256
(`7bc003cc38e087cd…`, 34,205,684,228 B) plus its base revision and DFlash2 companion revision.

## Why the artifact is not downloaded yet

It is 34.2 GB against 96 GB free. Downloading it before a working runtime exists would consume a
fifth of the remaining disk for a candidate that cannot yet be loaded. It is fetched the moment the
build succeeds, through `hf_hub_download` pinned to the manifest's revision with Xet disabled and
verified against the published sha256 — the same rule that caught two corrupt Q8 engram copies
earlier today.

## Status

BLOCKED on system packages (capability), not on design, source, hash, provenance or hardware.
