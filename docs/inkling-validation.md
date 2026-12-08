# Inkling Validation and Tuning

- **Date:** 2026-12-06
- **Status:** Experimental results

## Frozen Source

```text
Engine: slop-g906 source checkout
Branch: g906-try
HEAD: 49f12e52dc64a4db56102f3df82a76d08e8582c3
Base: slop.cpp fe738342866d4d9719ddeb0bc0c26229a380c7fa
Model: Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf, 16.27 GiB, 26.07B parameters
Patch SHA-256: a200067669e0962b1b9ddbed67b4d60dfd65397598e0d14dd6754b7c45ec1adc
Docker: mixa3607/rocm-gfx906:7.14-complete
```

The gfx906 patch was byte-identical to `G0ldd1/mi50-playground/llama.cpp/gfx906-kernels-ec3dac2.patch`. Common benchmark flags were `-sm tensor -ts 45/55 -fa 1 -ub 512 -p 0 -n 128` with internal AllReduce.

## Correctness

Backend command:

```bash
test-backend-ops test -o MUL_MAT -p "q4_K|q6_K"
```

Result: **206/206 supported tests passed**, exit 0. Unsupported combinations were not counted as numerical passes.

`GGML_G906_MMVQ_CHECK` initially failed in two ways:

1. The shared global `check_buf` caused a multi-GPU memory fault with graphs both on and off.
2. After introducing per-device scratch, graph capture caused `hipStreamSynchronize` to fail with `operation not permitted when stream is capturing`.

The isolated `d9701d3` fix makes scratch per-device and thread-local. With this fix and `GGML_CUDA_DISABLE_GRAPHS=1`:

```text
100 comparisons
max |diff| = 1.907e-06
BAD = 0
exit = 0
```

See `patches/check-buf-per-device.patch`. Check mode is not a performance benchmark.

## Performance A/B

| Experiment | TG128 tok/s |
|---|---:|
| All gfx906 components ON | **65.22 ± 0.58** |
| HIP Graphs OFF | 58.56 ± 0.31 |
| Default AllReduce | 59.67 ± 1.10 |
| MMVQ/MX/QCACHE/NORMQ OFF | 62.37 ± 0.50 |
| MMVQ OFF | 63.05 ± 0.51 |
| MX OFF | 65.36 ± 0.58 |
| QCACHE OFF | 65.17 ± 0.55 |
| NORMQ OFF | 65.42 ± 0.52 |

HIP Graphs contributed approximately 11.4% in this comparison, and internal AllReduce approximately 9.3%. The full kernel set contributed about 4.5%, primarily through MMVQ. Individual MX/QCACHE/NORMQ differences were within noise.

### KV cache at depth 53,248

| KV | TG128 tok/s |
|---|---:|
| F16 | **48.16 ± 0.87** |
| Q8_0 | 31.16 ± 0.71 |

Q8 KV was approximately 35% slower and is rejected as a decode optimization for this attention path.

### Other settings

| Setting | TG128 tok/s |
|---|---:|
| `MMVQ_PIPE` default | **65.22 ± 0.58** |
| `MMVQ_PIPE=2` | 58.07 ± 0.90 |
| `MMVQ_PIPE=4` | 62.66 ± 0.48 |
| `MMVQ_PIPE=8` | 61.18 ± 2.23 |
| Tensor split 40/60 | 64.37 ± 0.44 |
| Tensor split 50/50 | 65.64 ± 0.54 |

Forced `MMVQ_R=2` showed only about 0.5% over automatic selection in interleaved A/B/B/A runs, within noise. No split change produced a robust improvement over 45/55.

## Recommended Configuration

```text
-sm tensor -ts 45/55 -fa on -np 1 -ub 512
-c 65536 -ctk f16 -ctv f16
GGML_CUDA_ALLREDUCE=internal
HIP Graphs enabled
MMVQ_PIPE unset
MMVQ_R automatic
```

These Inkling graph results must not be transferred to Qwen4, where graph capture produced GPU Hang.

## Remaining Validation

- Clean build from a normal non-shared clone.
- Interleaved full-kernel A/B at 0/13K/53K.
- Backend coverage for every affected weight type.
- Repeated perplexity/KL checks at batch 1 and long context.
- Sustained server and checkpoint-restore testing.
- Separate DSpark and speculative-verify benchmarks.
- Numerical quality checks for any ported Ruby/Maya attention kernel.

Machine-readable results are in `results/inkling-ab.csv`. Real server context results are in `results/inkling-server-context.csv` and `docs/inkling-config.md`.
