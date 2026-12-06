#!/bin/bash
set -euo pipefail

SRC=${QWEN4_SRC:-$HOME/qwen4-g906/llama.cpp}
IMG=${ROCM_IMAGE:-mixa3607/rocm-gfx906:7.14-complete}
TARGETS=${TARGETS:-"llama-server llama-bench llama-cli llama-perplexity"}
BUILD_JOBS=${BUILD_JOBS:-14}

if [[ ! -f "$SRC/src/models/qwen4exp.cpp" ]]; then
  echo "Qwen4 source is not ready: $SRC" >&2
  exit 1
fi

docker run --rm --user 0 \
  -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
  -e TARGETS="$TARGETS" -e BUILD_JOBS="$BUILD_JOBS" \
  -v "$SRC:/src" -w /src "$IMG" bash -lc '
    set -e
    if ! command -v ninja >/dev/null || ! command -v cmake >/dev/null; then
      apt-get update -qq
      apt-get install -y -qq cmake ninja-build git python3 build-essential >/dev/null
    fi
    HIPCXX=$(/opt/rocm/bin/hipconfig -l)/clang HIP_PATH=/opt/rocm cmake -S . -B build-906 -G Ninja \
      -DGGML_HIP=ON -DGPU_TARGETS=gfx906 -DCMAKE_BUILD_TYPE=Release \
      -DLLAMA_CURL=OFF -DGGML_HIP_ROCWMMA_FATTN=OFF \
      -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=ON -DGGML_HIP_FORCE_MMQ=ON
    set +e
    ninja -C build-906 -j "$BUILD_JOBS" $TARGETS
    rc=$?
    set -e
    chown -R "$HOST_UID:$HOST_GID" build-906
    exit "$rc"
  '

for target in $TARGETS; do
  test -x "$SRC/build-906/bin/$target"
done

printf 'Build complete: %s/build-906/bin\n' "$SRC"
