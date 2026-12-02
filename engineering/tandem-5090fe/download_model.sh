#!/usr/bin/env bash
set -euo pipefail

readonly REPO="ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-GGUF"
readonly REVISION="65d53bc8be65123e255ff02f3ded958b6dbf54fd"
readonly BASE_URL="https://huggingface.co/${REPO}/resolve/${REVISION}"
readonly MODEL_DIR="${1:-/home/joe/models/tandem/deepseek-v41-flash-iq2-xxs}"
readonly HEADROOM_BYTES=$((60 * 1024 * 1024 * 1024))

readonly -a FILES=(
  "DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00001-of-00006.gguf"
  "DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00002-of-00006.gguf"
  "DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00003-of-00006.gguf"
  "DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00004-of-00006.gguf"
  "DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00005-of-00006.gguf"
  "DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf"
)
readonly -a SIZES=(
  5780704
  39535781184
  39736712000
  39036908384
  19923784832
  110595290816
)
readonly -a HASHES=(
  "f356f198561f56df36f7ab92d7238a926646d76de992c34f15bcb939a5f529b9"
  "25af3785ccf925f54137e1ead4c481a8952315dc0b1af6519a99407f67bce8f3"
  "8168d0998fc494def2e1952d83c131425a108660aae9d29190f5a8670ab62b48"
  "9eb9b4de1968f150dfc207eb31c27be9cd9b5666a9a6246bde8a22b184b4bee0"
  "7e35f6b4e6fc46f6c4b152b593d84d683c5ece695ae6ad734f556198c041bec1"
  "3dac4c54893ad7aa89103c0028500eadc78e74112cef3a2930a97e67dc9fb4f3"
)

mkdir -p "$MODEL_DIR"

remaining=0
for i in "${!FILES[@]}"; do
  path="$MODEL_DIR/${FILES[$i]}"
  present=0
  if [[ -f "$path" ]]; then
    present=$(stat -c %s "$path")
    if (( present > SIZES[i] )); then
      echo "refusing oversized partial file: $path ($present > ${SIZES[$i]})" >&2
      exit 2
    fi
  fi
  remaining=$((remaining + SIZES[i] - present))
done

available=$(df --output=avail -B1 "$MODEL_DIR" | tail -1 | tr -d ' ')
if (( available < remaining + HEADROOM_BYTES )); then
  echo "insufficient free space: available=$available remaining=$remaining required_headroom=$HEADROOM_BYTES" >&2
  exit 3
fi

for i in "${!FILES[@]}"; do
  name="${FILES[$i]}"
  path="$MODEL_DIR/$name"
  size="${SIZES[$i]}"
  expected="${HASHES[$i]}"

  if [[ -f "$path" ]] && [[ $(stat -c %s "$path") -eq $size ]]; then
    actual=$(sha256sum "$path" | awk '{print $1}')
    if [[ "$actual" == "$expected" ]]; then
      echo "verified existing: $name"
      continue
    fi
    echo "refusing full-size file with wrong hash: $name" >&2
    exit 4
  fi

  echo "downloading: $name"
  curl --fail --location --continue-at - --silent --show-error \
    --retry 12 --retry-delay 5 --retry-all-errors \
    --output "$path" "${BASE_URL}/${name}?download=true"

  actual_size=$(stat -c %s "$path")
  [[ "$actual_size" -eq "$size" ]] || {
    echo "size mismatch: $name expected=$size actual=$actual_size" >&2
    exit 5
  }
  actual=$(sha256sum "$path" | awk '{print $1}')
  [[ "$actual" == "$expected" ]] || {
    echo "SHA256 mismatch: $name expected=$expected actual=$actual" >&2
    exit 6
  }
  echo "verified downloaded: $name"
done

link="$MODEL_DIR/DeepSeek-V4.1-Flash-1017-GSQ-RCO-IQ2_XXS-00006-of-00006.gguf"
target="DeepSeek-V4.1-Flash-Engram-IQ4_NL.gguf"
if [[ -e "$link" || -L "$link" ]]; then
  [[ -L "$link" && $(readlink "$link") == "$target" ]] || {
    echo "refusing to replace existing shard-6 path: $link" >&2
    exit 7
  }
else
  ln -s "$target" "$link"
fi

echo "model complete: $MODEL_DIR"
