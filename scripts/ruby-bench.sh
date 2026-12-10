#!/bin/bash
# Ruby v2.0 benchmark on 2 x MI50: PP512, PP8192 and TG128 by pre-filled depth.
# Same shape as the llama-bench tables in this repository: one pre-filled depth per row, deterministic prompt for TG,
# synthetic token ids for PP, cache_n = 0 (every measurement is a full prompt computation).
#
# usage: ruby-bench.sh OUTDIR DEPTH [DEPTH...]
#
# Environment: ENGINE, MODEL, HEAD, LORA, PROMPT, MTP, GAP, REPS, TOKENS.
# A depth that does not fit is recorded as a RESULT line with status=does_not_fit and no numbers.
set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "usage: $0 OUTDIR DEPTH [DEPTH...]" >&2
  exit 2
fi

OUT=$1
shift
DEPTHS=("$@")

ENGINE=${ENGINE:-$HOME/ruby-v20-gfx906}
MODEL=${MODEL:-$HOME/Downloads/Qwen4-35B-A3B-heretic-Q4_K_M.gguf}
HEAD=${HEAD:-$HOME/Downloads/mtp-Qwen4-35B-A3B-1207-Q8_0.gguf}
LORA=${LORA:-$HOME/Downloads/qwen4-35b-a3b-ru-fix.gguf}
PROMPT=${PROMPT:-$HOME/dflash2-host/prompt113.txt}
MTP=${MTP:-3}
GAP=${GAP:-2}
REPS=${REPS:-3}
TOKENS=${TOKENS:-128}
PP_SIZES=${PP_SIZES:-"512 8192"}
MARGIN=512

mkdir -p "$OUT"
cd "$ENGINE" || exit 1

export G9_ENV="--network host -e G9_SPLIT=1,0 -e G9_VRAM_LIMIT_GB=14 -e G9_MULTI=1 -e G9_LORA=$LORA"

rd() { cat "$1" 2>/dev/null || echo 0; }

sample() {
  local c=$1 d h
  d=/sys/class/drm/card$c/device
  h=$(ls -d "$d"/hwmon/hwmon* 2>/dev/null | head -1)
  echo "$(date +%s) $c $(( $(rd "$h/temp2_input")/1000 )) $(( $(rd "$h/temp1_input")/1000 )) $(( $(rd "$h/power1_input")/1000000 )) $(( $(rd "$h/freq1_input")/1000000 )) $(( $(rd "$d/mem_info_vram_used")/1048576 ))"
}

MON=
stop_monitor() {
  if [[ -n "$MON" ]]; then
    kill "$MON" 2>/dev/null || true
    wait "$MON" 2>/dev/null || true
    MON=
  fi
}
trap stop_monitor EXIT

summary() {   # label, sensors file
  local label=$1 file=$2 c
  for c in 0 1; do
    awk -v c="$c" -v label="$label" '
      $2==c { if ($3>tj) tj=$3; if ($4>te) te=$4; if ($6>pw) pw=$6; if ($7>vr) vr=$7 }
      END {printf "SENSORS %s card=%d junction_max=%d edge_max=%d power_max=%d vram_max=%d\n", label, c, tj, te, pw, vr}
    ' "$file"
  done
}

for depth in "${DEPTHS[@]}"; do
  ctx=$((depth + MARGIN))
  first=1
  for pp in $PP_SIZES; do
    log="$OUT/pp$pp-depth$depth.log"
    if ! scripts/run.sh build/bin/g9-gen "$MODEL" --pp "$pp" --ctx $((depth + pp + MARGIN)) --temp 0 --depth "$depth" \
          --mtp-file "$HEAD" --mtp "$MTP" --mtp-gap "$GAP" > "$log" 2>&1; then
      if [[ $first -eq 1 ]] && grep -q "does not fit" "$log"; then
        echo "RESULT depth=$depth kind=fit status=does_not_fit"
        continue 2
      fi
      echo "RESULT depth=$depth kind=pp$pp status=failed"
      continue
    fi
    first=0
    grep -E "^pp$pp @ depth" "$log" | while read -r line; do
      run=$(echo "$line" | sed -E 's/.* run ([0-9]+):.*/\1/')
      tps=$(echo "$line" | sed -E 's/.*\(([0-9.]+) tok\/s\).*/\1/')
      echo "RESULT depth=$depth kind=pp$pp rep=$run tok_s=$tps"
    done
  done

  for rep in $(seq 1 "$REPS"); do
    log="$OUT/tg-depth$depth-rep$rep.log"
    sensors="$OUT/sensors-depth$depth-rep$rep.log"
    : > "$sensors"
    ( while :; do sample 0 >> "$sensors"; sample 1 >> "$sensors"; sleep 0.5; done ) & MON=$!
    scripts/run.sh build/bin/g9-gen "$MODEL" -f "$PROMPT" -n "$TOKENS" --ctx "$ctx" --temp 0 --depth "$depth" \
      --mtp-file "$HEAD" --mtp "$MTP" --mtp-gap "$GAP" > "$log" 2>&1
    stop_monitor
    tps=$(grep -oE "decode [0-9]+ tokens [0-9.]+ s \([0-9.]+ tok/s\)" "$log" | sed -E 's/.*\(([0-9.]+) tok\/s\)/\1/' || true)
    acc=$(grep -oE "[0-9.]+ drafts accepted a cycle \([0-9.]+ %\)" "$log" | sed -E 's/.*\(([0-9.]+) %\)/\1/' || true)
    tpc=$(grep -oE "[0-9.]+ tokens a cycle" "$log" | sed -E 's/ ([0-9.]+) tokens a cycle/\1/' || true)
    drafts=$(grep -oE "adaptive depth \(gap [0-9.]+\): [0-9.]+ drafts a cycle" "$log" | sed -E 's/.*: ([0-9.]+) drafts a cycle/\1/' || true)
    echo "RESULT depth=$depth kind=tg rep=$rep tok_s=${tps:-0} acceptance=${acc:-0} tokens_per_cycle=${tpc:-0} drafts_per_cycle=${drafts:-0}"
    summary "depth=$depth rep=$rep" "$sensors"
  done
done
