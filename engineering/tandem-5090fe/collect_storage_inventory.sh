#!/usr/bin/env bash
set -euo pipefail

readonly OUTPUT=${1:-/home/joe/tandem-commissioning/engineering/tandem-5090fe/evidence/storage-inventory.txt}
mkdir -p -- "$(dirname -- "$OUTPUT")"
{
  date -u '+timestamp_utc=%Y-%m-%dT%H:%M:%SZ'
  echo '## lsblk'
  lsblk -b -e7 -o NAME,PATH,TYPE,SIZE,FSTYPE,FSVER,LABEL,UUID,MOUNTPOINTS,FSAVAIL,FSUSE%,ROTA,RO,MODEL,SERIAL
  echo '## df'
  df -B1 -T / /mnt/llm
  echo '## controllers'
  for controller in /sys/class/nvme/nvme*; do
    [[ -e "$controller" ]] || continue
    printf '%s model=' "$(basename -- "$controller")"
    tr -d '\n' < "$controller/model"
    printf ' address=%s current_link=' "$(cat "$controller/address")"
    address=$(cat "$controller/address")
    cat "/sys/bus/pci/devices/$address/current_link_speed" "/sys/bus/pci/devices/$address/current_link_width" 2>/dev/null | tr '\n' ' '
    echo
  done
  echo '## windows-volume-access'
  udisksctl info -b /dev/nvme1n1p3 2>/dev/null | sed -n '1,100p'
  echo 'health_hibernation_writability=NOT_VERIFIED_NONINTERACTIVE_PRIVILEGE_REQUIRED'
  echo 'windows_files_modified=NO'
} > "$OUTPUT"
echo "$OUTPUT"
