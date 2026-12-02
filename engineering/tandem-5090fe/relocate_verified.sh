#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
    echo "usage: $0 SOURCE_DIR DEST_DIR MANIFEST_DIR" >&2
    exit 64
fi

source_dir=${1%/}
dest_dir=${2%/}
manifest_dir=${3%/}

if [[ ! -d "$source_dir" || -L "$source_dir" ]]; then
    echo "source must be a real directory: $source_dir" >&2
    exit 65
fi
if [[ -e "$dest_dir" || -L "$dest_dir" ]]; then
    echo "destination already exists: $dest_dir" >&2
    exit 66
fi
if [[ "$source_dir" != /home/joe/models/bakeoff/* ]]; then
    echo "refusing unexpected source scope: $source_dir" >&2
    exit 67
fi
if [[ "$dest_dir" != /mnt/llm/archive/models/bakeoff/* ]]; then
    echo "refusing unexpected destination scope: $dest_dir" >&2
    exit 68
fi

source_bytes=$(du -sb -- "$source_dir" | awk '{print $1}')
dest_parent=$(dirname -- "$dest_dir")
mkdir -p -- "$manifest_dir" "$dest_parent"
available_bytes=$(df -B1 --output=avail "$dest_parent" | tail -n 1 | tr -d ' ')
headroom=$((16 * 1024 * 1024 * 1024))
if (( available_bytes < source_bytes + headroom )); then
    echo "insufficient destination capacity: need source plus 16 GiB headroom" >&2
    exit 69
fi

name=$(basename -- "$source_dir")
source_hashes="$manifest_dir/${name}.source.sha256"
dest_hashes="$manifest_dir/${name}.destination.sha256"
receipt="$manifest_dir/${name}.relocation.tsv"

(
    cd "$source_dir"
    find . -type f -print0 | sort -z | xargs -0 sha256sum
) > "$source_hashes"

rsync -aHAX --numeric-ids --sparse --info=stats2 -- "$source_dir/" "$dest_dir/"

(
    cd "$dest_dir"
    find . -type f -print0 | sort -z | xargs -0 sha256sum
) > "$dest_hashes"
cmp --silent "$source_hashes" "$dest_hashes"

dest_bytes=$(du -sb -- "$dest_dir" | awk '{print $1}')
if [[ "$source_bytes" != "$dest_bytes" ]]; then
    echo "size mismatch: source=$source_bytes destination=$dest_bytes" >&2
    exit 70
fi

source_owner=$(stat -c '%U:%G' "$source_dir")
source_mode=$(stat -c '%a' "$source_dir")
staged="${source_dir}.relocation-source-$(date -u +%Y%m%dT%H%M%SZ)"
mv -- "$source_dir" "$staged"
ln -s -- "$dest_dir" "$source_dir"

if [[ $(readlink -f -- "$source_dir") != "$dest_dir" ]]; then
    echo "symlink validation failed; restoring source" >&2
    rm -- "$source_dir"
    mv -- "$staged" "$source_dir"
    exit 71
fi
(
    cd "$source_dir"
    find . -type f -print0 | sort -z | xargs -0 sha256sum
) | cmp --silent - "$dest_hashes"

printf 'timestamp_utc\tsource\tdestination\tbytes\towner\tmode\tsha256_manifest\n' > "$receipt"
printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$source_dir" "$dest_dir" \
    "$source_bytes" "$source_owner" "$source_mode" "$dest_hashes" >> "$receipt"

# The destination and compatibility symlink have both been re-read and verified.
rm -rf --one-file-system -- "$staged"
sync -f "$dest_parent"
echo "relocation verified: $source_dir -> $dest_dir ($source_bytes bytes)"
