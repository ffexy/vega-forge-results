#!/bin/bash
set -euo pipefail

if [[ $# -lt 5 ]]; then
  echo "usage: $0 LABEL CTX UBATCH OUTDIR DEPTH [DEPTH...]" >&2
  exit 2
fi

LABEL=$1
CTX=$2
UB=$3
OUT=$4
shift 4
DEPTHS=("$@")

SRC=$HOME/slop-g906
MODEL_DIR=$HOME/inkling
MODEL=Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf
IMAGE=mixa3607/rocm-gfx906:7.14-complete
NAME=vega-forge-context-bench
MON=

mkdir -p "$OUT"

rd() { cat "$1" 2>/dev/null || echo 0; }
sample() {
  local c=$1 d h
  d=/sys/class/drm/card$c/device
  h=$(ls -d "$d"/hwmon/hwmon* 2>/dev/null | head -1)
  echo "$(date +%s) $c $(( $(rd "$h/temp2_input")/1000 )) $(( $(rd "$h/temp1_input")/1000 )) $(( $(rd "$h/temp3_input")/1000 )) $(( $(rd "$h/power1_input")/1000000 )) $(( $(rd "$h/freq1_input")/1000000 )) $(( $(rd "$d/mem_info_vram_used")/1048576 ))"
}
monitor() {
  local file=$1
  while :; do
    sample 0 >> "$file"
    sample 1 >> "$file"
    sleep 0.5
  done
}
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

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" \
  --device /dev/kfd --device /dev/dri --group-add video --ipc=host \
  -e HSA_OVERRIDE_GFX_VERSION=9.0.6 -e GGML_CUDA_ALLREDUCE=internal \
  -e LD_LIBRARY_PATH=/src/build-906/bin \
  -v "$SRC:/src:ro" -v "$MODEL_DIR:/models:ro" -p 127.0.0.1:8080:8080 \
  "$IMAGE" /src/build-906/bin/llama-server -m "/models/$MODEL" \
  -sm tensor -ts 45/55 -fa on -np 1 -ub "$UB" -c "$CTX" \
  -ctk f16 -ctv f16 --cache-ram 0 -lv 4 \
  --jinja --host 0.0.0.0 --port 8080 > "$OUT/$LABEL-container.id"

for _ in $(seq 1 120); do
  if curl -sf http://127.0.0.1:8080/health >/dev/null; then
    break
  fi
  if ! docker ps -q --filter "name=^/${NAME}$" | grep -q .; then
    docker logs "$NAME" > "$OUT/$LABEL-server.log" 2>&1 || true
    cat "$OUT/$LABEL-server.log" >&2
    exit 1
  fi
  sleep 1
done
curl -sf http://127.0.0.1:8080/health >/dev/null

: > "$OUT/$LABEL-summary.txt"
index=0
for depth in "${DEPTHS[@]}"; do
  index=$((index + 1))
  sensors="$OUT/$LABEL-sensors-$index-$depth.log"
  request="$OUT/$LABEL-request-$index-$depth.log"
  : > "$sensors"
  monitor "$sensors" & MON=$!
  set +e
  python3 "$HOME/depth.py" "$depth" > "$request" 2>&1
  rc=$?
  set -e
  stop_monitor
  echo "=== $LABEL depth=$depth exit=$rc ==="
  cat "$request"
  for c in 0 1; do
    awk -v c="$c" -v label="$LABEL" -v depth="$depth" '
      $2==c {
        if ($3>tj) tj=$3; if ($4>te) te=$4; if ($5>tm) tm=$5;
        if ($6>pw) pw=$6; if ($8>vr) vr=$8;
        if ($7>0 && (mn==0 || $7<mn)) mn=$7
      }
      END {printf "%s depth=%s card=%d junction_max=%dC edge_max=%dC mem_max=%dC power_max=%dW sclk_min=%dMHz vram_max=%dMiB\n",label,depth,c,tj,te,tm,pw,mn,vr}
    ' "$sensors" | tee -a "$OUT/$LABEL-summary.txt"
  done
  if [[ $rc -ne 0 ]]; then
    exit "$rc"
  fi
done

docker stop -t 10 "$NAME" >/dev/null
docker logs "$NAME" > "$OUT/$LABEL-server.log" 2>&1
docker rm "$NAME" >/dev/null
trap - EXIT
