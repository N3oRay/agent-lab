#!/bin/bash
cd "$HOME/IA/llama.cpp" || exit 1
unset LLAMA_API_KEY LLAMA_ARG_API_KEY_FILE
unset LLAMA_API_KEY LLAMA_ARG_API_KEY_FILE
exec ./build-vulkan/bin/llama-server \
  -m "$HOME/IA/qwen2.5-coder-1.5b-instruct-q4_k_m.gguf" \
  -t 2 -ngl 99 \
  -c 8192 \
  --host 127.0.0.1 --port 8090
