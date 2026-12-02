#!/usr/bin/env bash
set -euo pipefail

readonly SOURCE_ROOT=/home/joe/Downloads
readonly DEST_ROOT=/mnt/llm/archive/downloads/2026-10-31
readonly MANIFEST_DIR=/home/joe/tandem-commissioning/engineering/tandem-5090fe/evidence/storage-relocation
readonly HEADROOM_BYTES=$((16 * 1024 * 1024 * 1024))
readonly -a FILES=(
  'Unconfirmed 666103.crdownload'
  'Unconfirmed 754781.crdownload'
  'bfb20a0f227ffcaee4837e578864c29c9c3ce25c31bc02508f2346271ebe51e5-2026-10-31-13-28-56-df7f96488024484a90e92237a28a0bcc.zip'
  'bfb20a0f227ffcaee4837e578864c29c9c3ce25c31bc02508f2346271ebe51e5-2026-10-31-13-28-56-df7f96488024484a90e92237a28a0bcc(1).zip'
  'bfb20a0f227ffcaee4837e578864c29c9c3ce25c31bc02508f2346271ebe51e5-2026-10-31-13-28-56-df7f96488024484a90e92237a28a0bcc(1).m9Dnyc2r.zip.part'
)

mkdir -p -- "$DEST_ROOT" "$MANIFEST_DIR"
receipt="$MANIFEST_DIR/download-archives.relocation.tsv"
hashes="$MANIFEST_DIR/download-archives.sha256"

already_done=1
for name in "${FILES[@]}"; do
  src="$SOURCE_ROOT/$name"
  dest="$DEST_ROOT/$name"
  if [[ ! -L "$src" || $(readlink -f -- "$src") != "$dest" || ! -f "$dest" ]]; then
    already_done=0
    break
  fi
done
if (( already_done )); then
  echo "download archive relocation already verified"
  exit 0
fi

total=0
remaining=0
for name in "${FILES[@]}"; do
  src="$SOURCE_ROOT/$name"
  dest="$DEST_ROOT/$name"
  [[ -f "$src" && ! -L "$src" ]] || { echo "invalid source: $src" >&2; exit 65; }
  if lsof -t -- "$src" 2>/dev/null | grep -q .; then
    echo "source is open by a process: $src" >&2
    exit 66
  fi
  size=$(stat -c %s -- "$src")
  present=0
  [[ ! -e "$dest" || -f "$dest" ]] || { echo "invalid destination: $dest" >&2; exit 67; }
  [[ -f "$dest" ]] && present=$(stat -c %s -- "$dest")
  (( present <= size )) || { echo "oversized destination: $dest" >&2; exit 68; }
  total=$((total + size))
  remaining=$((remaining + size - present))
done

available=$(df -B1 --output=avail "$DEST_ROOT" | tail -n 1 | tr -d ' ')
(( available >= remaining + HEADROOM_BYTES )) || {
  echo "insufficient SATA capacity: available=$available remaining=$remaining headroom=$HEADROOM_BYTES" >&2
  exit 69
}

: > "$hashes"
for name in "${FILES[@]}"; do
  src="$SOURCE_ROOT/$name"
  dest="$DEST_ROOT/$name"
  expected=$(sha256sum -- "$src" | awk '{print $1}')
  printf '%s  %s\n' "$expected" "$name" >> "$hashes"
  rsync -aHAX --numeric-ids --sparse --partial -- "$src" "$dest"
  actual=$(sha256sum -- "$dest" | awk '{print $1}')
  [[ "$actual" == "$expected" ]] || { echo "hash mismatch: $name" >&2; exit 70; }
done

printf 'timestamp_utc\tsource_root\tdestination_root\tbytes\tsha256_manifest\n' > "$receipt"
printf '%s\t%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  "$SOURCE_ROOT" "$DEST_ROOT" "$total" "$hashes" >> "$receipt"

for name in "${FILES[@]}"; do
  src="$SOURCE_ROOT/$name"
  dest="$DEST_ROOT/$name"
  staged="${src}.relocation-source"
  [[ ! -e "$staged" ]] || { echo "staging path already exists: $staged" >&2; exit 71; }
  mv -- "$src" "$staged"
  ln -s -- "$dest" "$src"
  if [[ $(readlink -f -- "$src") != "$dest" ]]; then
    rm -- "$src"
    mv -- "$staged" "$src"
    echo "symlink readback mismatch: $name" >&2
    exit 72
  fi
  rm -- "$staged"
done

sync -f "$DEST_ROOT"
echo "download archives relocated and verified: $total bytes"
