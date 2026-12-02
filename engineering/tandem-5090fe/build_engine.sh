#!/usr/bin/env bash
set -euo pipefail

readonly REPOSITORY="https://github.com/ewhacc/tandem.cpp.git"
readonly COMMIT="8d077f9fac33cc5f5646c56115d956fb260e4090"
readonly SOURCE="/home/joe/src/tandem.cpp-8d077f9fac33"
readonly BUILD_TREE="$SOURCE/tandem-base"
readonly INSTALL="/home/joe/engines/tandem.cpp/v0.5.2-8d077f9fac33-sm120"

if [[ ! -d "$SOURCE/.git" ]]; then
  git clone "$REPOSITORY" "$SOURCE"
  git -C "$SOURCE" checkout --detach "$COMMIT"
fi

[[ $(git -C "$SOURCE" rev-parse HEAD) == "$COMMIT" ]] || {
  echo "source commit mismatch: $SOURCE" >&2
  exit 2
}
git -C "$SOURCE" diff --quiet || {
  echo "refusing modified tandem.cpp source: $SOURCE" >&2
  exit 3
}
[[ $(cat "$SOURCE/BASE_COMMIT") == "f5222f25c" ]] || {
  echo "unexpected llama.cpp base commit" >&2
  exit 4
}
[[ -x /usr/local/cuda-13.4/bin/nvcc ]] || {
  echo "CUDA 13.4 compiler not found" >&2
  exit 5
}

PATH="/usr/local/cuda-13.4/bin:$PATH" CMAKE_BUILD_PARALLEL_LEVEL=8 \
  bash "$SOURCE/build.sh" "$BUILD_TREE" \
    -DCMAKE_CUDA_ARCHITECTURES=120 \
    -DCMAKE_BUILD_RPATH_USE_ORIGIN=ON

mkdir -p "$INSTALL"
cp -a "$BUILD_TREE/build/bin/." "$INSTALL/"
cp -a "$SOURCE/tandem-run.py" "$INSTALL/"

"$INSTALL/llama-server" --version
cuda_elfs=$(/usr/local/cuda-13.4/bin/cuobjdump --list-elf "$INSTALL/libggml-cuda.so")
[[ "$cuda_elfs" == *sm_120a* ]] || {
  echo "installed CUDA library has no sm_120a cubin" >&2
  exit 6
}
sha256sum "$INSTALL/llama-server" "$INSTALL/libggml-cuda.so"
