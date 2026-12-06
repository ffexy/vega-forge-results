#!/bin/bash
set -euo pipefail

NAME=${NAME:-inkling}
MODEL=${MODEL:-/home/ffexy/inkling/Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf}
SRC=${SRC:-/home/ffexy/slop-g906}
IMAGE=${IMAGE:-mixa3607/rocm-gfx906:7.14-complete}

docker rm -f "$NAME" 2>/dev/null || true

docker run --rm --name "$NAME" -it \
  --device /dev/kfd --device /dev/dri --group-add video --ipc=host \
  -e HSA_OVERRIDE_GFX_VERSION=9.0.6 \
  -e GGML_CUDA_ALLREDUCE=internal \
  -e LD_LIBRARY_PATH=/src/build-906/bin \
  -v "$SRC:/src" -v "$(dirname "$MODEL"):/models" \
  -p 127.0.0.1:8080:8080 \
  "$IMAGE" /src/build-906/bin/llama-server \
  -m "/models/$(basename "$MODEL")" \
  -sm tensor -ts 45/55 -fa on -np 1 -ub 256 \
  -c 98304 -ctk f16 -ctv f16 --cache-ram 0 \
  --jinja --host 0.0.0.0 --port 8080
