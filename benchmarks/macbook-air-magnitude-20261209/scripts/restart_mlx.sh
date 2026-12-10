#!/bin/sh
cd "$HOME" || exit 1
nohup "$HOME/mlx312/bin/python" -m mlx_lm server \
  --model keXjos/Qwen3.8-9B-mlx-4Bit \
  --host 127.0.0.1 --port 10240 \
  --max-tokens 4096 --temp 0.0 --prompt-cache-size 4 \
  --chat-template-args '{"enable_thinking": false}' >> "$HOME/mlx-server.log" 2>&1 &
echo "$!"
