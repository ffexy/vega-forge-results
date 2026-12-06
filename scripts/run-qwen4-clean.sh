#!/bin/bash
set -euo pipefail

NAME=${NAME:-qwen4}
MODEL=${MODEL:-/home/ffexy/Downloads/Qwen4-35B-A3B-heretic-Q4_K_M.gguf}
SRC=${SRC:-/home/ffexy/qwen4-g906/llama.cpp}
IMAGE=${IMAGE:-mixa3607/rocm-gfx906:7.14-complete}

docker rm -f "$NAME" 2>/dev/null || true

docker run --rm --name "$NAME" -it \
  --device /dev/kfd --device /dev/dri --group-add video --ipc=host \
  -e HSA_OVERRIDE_GFX_VERSION=9.0.6 \
  -e GGML_CUDA_ALLREDUCE=internal \
  -e GGML_CUDA_DISABLE_GRAPHS=1 \
  -e LD_LIBRARY_PATH=/src/build-906/bin \
  -v "$SRC:/src:ro" -v "$(dirname "$MODEL"):/models:ro" \
  -p 127.0.0.1:8080:8080 \
  "$IMAGE" /src/build-906/bin/llama-server \
  -m "/models/$(basename "$MODEL")" \
  -ngl 99 -sm tensor -ts 50/50 -fa on -np 1 -ub 256 \
  -c 32768 -ctk f16 -ctv f16 --cache-ram 0 \
  --reasoning off --jinja --host 0.0.0.0 --port 8080
