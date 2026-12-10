#!/usr/bin/env bash
# Roll the abliterated lane back to the pre-integration configuration.
# Fences admission first, then stops the lane (ExecStopPost restores GPU1 production),
# then removes the Hermes registry entries. Any failed check aborts the sequence.
set -eu
BK=/home/joe/.config/llama-swap/config.yaml.bak-pre-abliterated-20261209T223618
test -f "$BK"
if grep -q qwen4-35b-a3b-gsq-rco-iq3s-abliterated "$BK"; then
  echo "backup already contains the entry; refusing" >&2; exit 1
fi
cp "$BK" /home/joe/.config/llama-swap/config.yaml
/home/joe/.local/bin/llama-swap -config /home/joe/.config/llama-swap/config.yaml -validate
# Fail closed: an unreadable model list is not evidence that the entry is gone.
if ! MODELS=$(curl -sf http://127.0.0.1:8080/v1/models); then
  echo "cannot read /v1/models; admission state unknown, refusing to stop the lane" >&2; exit 1
fi
if printf '%s' "$MODELS" | grep -q qwen4-abliterated; then
  echo "entry still advertised after rollback; refusing to stop the lane" >&2; exit 1
fi
systemctl --user stop gsq-lane-gpu1-abliterated.service
test "$(systemctl --user is-active gsq-lane-gpu1-abliterated.service)" = inactive
test "$(systemctl --user is-active gsq-lane-gpu1-mtp002.service)" = active
curl -sf http://127.0.0.1:18999/health >/dev/null
test ! -e /home/joe/.local/state/inference-lane-lease/gpu1.claim
hermes -p hermes-supervisor config unset providers.codebreaker.models.qwen4-35b-a3b-gsq-rco-iq3s-abliterated
hermes -p hermes-supervisor config unset providers.codebreaker.models.qwen4-abliterated
echo "rollback complete: lane removed, production serving on :18999"
