#!/bin/bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 ENGINE_DIR LABEL" >&2
  exit 2
fi

SRC=$1
LABEL=$2
UB=${UB:-256}
DEPTHS=${DEPTHS:-0,8192}
REPS=${REPS:-3}
CTK=${CTK:-f16}
CTV=${CTV:-f16}
MODEL_DIR=$HOME/Downloads
MODEL=Qwen4-35B-A3B-heretic-Q4_K_M.gguf
IMAGE=mixa3607/rocm-gfx906:7.14-complete
OUT=$HOME/vega-forge-results/qwen4-15dd330
NAME=qwen4-bench-$LABEL
SENS=$OUT/$LABEL-sensors.log
MON=

mkdir -p "$OUT"
: > "$SENS"

stop_monitor() {
  if [[ -n "$MON" ]]; then
    kill "$MON" 2>/dev/null || true
    wait "$MON" 2>/dev/null || true
    MON=
  fi
}
cleanup() {
  stop_monitor
  docker rm -f "$NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT

(
  while :; do
    for c in 0 1; do
      d=/sys/class/drm/card$c/device
      h=$(ls -d "$d"/hwmon/hwmon* 2>/dev/null | head -1)
      j=$(( $(cat "$h/temp2_input" 2>/dev/null || echo 0)/1000 ))
      p=$(( $(cat "$h/power1_input" 2>/dev/null || echo 0)/1000000 ))
      s=$(( $(cat "$h/freq1_input" 2>/dev/null || echo 0)/1000000 ))
      v=$(( $(cat "$d/mem_info_vram_used")/1048576 ))
      echo "$(date +%s) $c $j $p $s $v" >> "$SENS"
      if [[ $j -ge 105 ]]; then
        docker stop -t 5 "$NAME" >/dev/null 2>&1 || true
      fi
    done
    sleep 1
  done
) & MON=$!

set +e
docker run --rm --name "$NAME" \
  --device /dev/kfd --device /dev/dri --group-add video --ipc=host \
  -e HSA_OVERRIDE_GFX_VERSION=9.0.6 \
  -e GGML_CUDA_ALLREDUCE=internal \
  -e GGML_CUDA_DISABLE_GRAPHS=1 \
  -e LD_LIBRARY_PATH=/src/build-906/bin \
  -v "$SRC:/src:ro" -v "$MODEL_DIR:/models:ro" -w /src \
  "$IMAGE" /src/build-906/bin/llama-bench \
  -m "/models/$MODEL" -ngl 99 -sm tensor -ts 50/50 -fa 1 -ub "$UB" \
  -ctk "$CTK" -ctv "$CTV" \
  -d "$DEPTHS" -p 512 -n 128 -r "$REPS" 2>&1 | tee "$OUT/$LABEL-bench.log"
rc=${PIPESTATUS[0]}
set -e
stop_monitor

for c in 0 1; do
  awk -v c="$c" '
    $2==c {
      if ($3>j) j=$3; if ($4>p) p=$4; if ($6>v) v=$6;
      if ($5>0 && (m==0 || $5<m)) m=$5
    }
    END {printf "card=%d junction_max=%dC power_max=%dW sclk_min=%dMHz vram_max=%dMiB\n",c,j,p,m,v}
  ' "$SENS" | tee -a "$OUT/$LABEL-peaks.txt"
done

echo "exit=$rc" | tee "$OUT/$LABEL-bench.exit.txt"
exit "$rc"
