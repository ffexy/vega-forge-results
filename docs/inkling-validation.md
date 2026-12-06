# VEGA FORGE — Inkling/slop-g906 validation and tuning, 2026-12-06

## Frozen source and provenance

- Working source: `/home/ffexy/slop-g906`
- Branch: `g906-try`
- HEAD: `49f12e52dc64a4db56102f3df82a76d08e8582c3`
- Base: `slop.cpp fe738342866d4d9719ddeb0bc0c26229a380c7fa`
- Working tree: no tracked modifications; only untracked `gfx906-kernels-ec3dac2.patch`
- Patch SHA-256: `a200067669e0962b1b9ddbed67b4d60dfd65397598e0d14dd6754b7c45ec1adc`
- The patch is byte-identical to `G0ldd1/mi50-playground/llama.cpp/gfx906-kernels-ec3dac2.patch`.
- Docker image: `mixa3607/rocm-gfx906:7.14-complete`, digest `sha256:2dfc7673bc16a68ad1b3b72d4e9ec9304f335f8a41c037143e58f1541538b3ae`
- Model: `Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf`, 16.27 GiB, 26.07B parameters
- Common benchmark flags: `-sm tensor -ts 45/55 -fa 1 -ub 512 -p 0 -n 128`
- Common optimized environment: `HSA_OVERRIDE_GFX_VERSION=9.0.6`, `GGML_CUDA_ALLREDUCE=internal`

## Confirmed quality results

### test-backend-ops

- `test-backend-ops test -o MUL_MAT -p "q4_K|q6_K"` on one ROCm device
- **206/206 supported tests passed**, 2/2 backends passed, exit 0
- Unsupported F16-input combinations remain unsupported and are not counted as numerical passes
- Log: `backend-ops-q4k-q6k.log`

### GGML_G906_MMVQ_CHECK

Original check harness failed in two independent ways:

1. With the original single global `check_buf`, both graph-on and graph-off runs ended in a GPU memory fault in `g906::mmvq1_kernel`, exit 139.
2. With per-device/thread-local scratch but graph capture enabled, checking progressed to 100 comparisons and then failed with `operation not permitted when stream is capturing` at `hipStreamSynchronize`.

Final diagnostic configuration:

- Isolated source: `/home/ffexy/slop-g906-checkfix`
- Isolated commit: `d9701d3 ggml-cuda: make gfx906 MMVQ check multi-GPU safe`
- Change: `check_buf` scratch is per device and thread-local
- Environment: `GGML_G906_MMVQ_CHECK=1`, `GGML_CUDA_DISABLE_GRAPHS=1`, `GGML_CUDA_ALLREDUCE=internal`
- Result: **100 comparisons, max |diff| = 1.907e-06, 0 BAD markers, no memory fault, no capture error, exit 0**
- The benchmark speed in check mode is not a performance result: checking synchronizes and runs stock reference kernels

Logs:

- `mmvq-check.log` — original failure with graphs enabled
- `mmvq-check-original-nograph.log` — original failure with graphs disabled
- `mmvq-check-per-device.log` — per-device fix, graph-capture synchronization failure
- `mmvq-check-final.log` — passing per-device + graphs-off run

## Measured performance experiments

These are preliminary `llama-bench` results, mostly three repetitions. They are not all interleaved final-release A/B/B/A runs.

### Normal optimized path

- Normal tg128: **65.10 tok/s** (one repetition)
- HIP Graph ON: **65.22 ± 0.58 tok/s**
- HIP Graph OFF (`GGML_CUDA_DISABLE_GRAPHS=1`): **58.56 ± 0.31 tok/s**
- HIP Graph contribution: approximately **+11.4%**

### AllReduce

- `GGML_CUDA_ALLREDUCE=internal`: **65.22 ± 0.58 tok/s**
- Default AllReduce: **59.67 ± 1.10 tok/s**
- Internal contribution: approximately **+9.3%** in this run

### Kernel component switches

| Mode | tg128 tok/s |
|---|---:|
| All gfx906 components enabled | 65.22 ± 0.58 |
| MMVQ/MX/QCACHE/NORMQ all disabled | 62.37 ± 0.50 |
| MMVQ disabled | 63.05 ± 0.51 |
| MX disabled | 65.36 ± 0.58 |
| QCACHE disabled | 65.17 ± 0.55 |
| NORMQ disabled | 65.42 ± 0.52 |

Preliminary interpretation: total gfx906 kernel contribution is about **4.5%** here, primarily MMVQ. MX/QCACHE/NORMQ differences on short decode are within noise and need interleaved testing before attribution.

### KV cache at depth 53,248

| KV type | tg128 @ d53248 |
|---|---:|
| F16 | **48.16 ± 0.87 tok/s** |
| Q8_0 | **31.16 ± 0.71 tok/s** |

Q8_0 KV is approximately **35% slower**. Reject it as a decode-speed optimization on the current slop gfx906 attention path. It remains a memory-capacity option only.

### GGML_G906_MMVQ_PIPE

| Setting | tg128 tok/s |
|---|---:|
| Default | **65.22 ± 0.58** |
| PIPE=2 | 58.07 ± 0.90 |
| PIPE=4 | 62.66 ± 0.48 |
| PIPE=8 | 61.18 ± 2.23 |

All tested PIPE values are slower. Keep the default off.

### GGML_G906_MMVQ_R

Initial R=2 result was 66.26 tok/s, but interleaved A/B/B/A with five repetitions gave:

| Mode | Run 1 | Run 2 | Mean |
|---|---:|---:|---:|
| Default auto pick_r | 65.54 ± 0.41 | 65.56 ± 0.39 | **65.55** |
| R=2 | 66.00 ± 0.39 | 65.71 ± 0.41 | **65.86** |

The approximately **0.5%** difference is within noise. Keep automatic `pick_r`; no R=2 performance commit is justified.

### Tensor split

| Split | tg128 tok/s |
|---|---:|
| Current 45/55 | about **65.2–65.6** |
| 40/60 | 64.37 ± 0.44 |
| 50/50 | 65.64 ± 0.54 |

No robust improvement over 45/55. Keep the working split.

## Current recommended configuration

No working-script change is justified by these experiments. Keep:

```text
-sm tensor -ts 45/55 -fa on -np 1 -ub 512
-c 65536 -ctk f16 -ctv f16
GGML_CUDA_ALLREDUCE=internal
HIP Graphs enabled
MMVQ_PIPE unset
MMVQ_R unset / automatic pick_r
```

## GitHub research conclusions

- HIP Graph capture is already active and useful; do not treat it as a missing feature.
- Upstream PR `#33448` (Vega20 MMVQ-to-MMQ crossover) targets speculative verify columns 6–8. Test it with DSpark/verify, not as a plain-decode optimization.
- Upstream PR `#33507` depth_mix vectorization and `#33504` short-conv fusion have corresponding optimizations already present in this fork; do not blindly reapply them.
- PR `#30344` measured FATTN tile changes for D64/D256, not Inkling's D128; no direct benefit is established.
- Ruby's `G9_INK_DA` decode attention and split attention show roughly +7–8% at longer contexts on its own engine. These are source-porting hypotheses, not environment variables recognized by slop.cpp.
- PR `#31625` HIP fast-math is experimental and needs numerical regression coverage before a performance build.

## Remaining tests before public performance claims / upstream PRs

1. Clean full build from a normal non-shared clone; eliminate the `.git/objects/info/alternates` errors seen in the isolated checkfix build.
2. Interleaved A/B/B/A on the same binary for full kernels vs all-off, at depth 0, 13K and 53K; include PP and TG, VRAM and temperatures.
3. Component-wise QCACHE/NORMQ tests at longer context before claiming their individual contribution.
4. Full `test-backend-ops` coverage for every weight type touched by the complete patch, not only Q4_K/Q6_K.
5. MMVQ_CHECK using the isolated per-device fix with graphs disabled; retain original/fixed control logs.
6. Repeat perplexity/KL comparisons on the exact current commit, including batch 1 and long-context checks.
7. A sustained server run with prompt-cache/checkpoint restore coverage; upstream issue `#33762` documents a ROCm H2D state-restore failure mode worth covering.
8. DSpark code/prose measurements with and without the Vega20 verify crossover; do not mix these with plain decode.
9. Any Ruby decode-attention port must include KLD/top-token checks at short and long context.
10. Power-cap experiments at 170/190 W require separate confirmation, fixed monitoring and thermal limits; they were not performed here.

## Suggested upstream reports

- `thejacer/slop.cpp`: the complete Q4_K_M A/B report plus the isolated `d9701d3` diagnostic fix.
- `G0ldd1/mi50-playground`: exact patch-hash match, slop-base port details, Q4_K_M results, and the two independent MMVQ_CHECK harness failures with the passing control.
- Do not publish or send anything until the user reviews the final text and destination.
