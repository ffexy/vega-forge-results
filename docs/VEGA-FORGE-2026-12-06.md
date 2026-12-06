# VEGA FORGE — Dual MI50 Inference Report

- **Date:** 2026-12-06
- **Status:** Experimental results, not a production release
- **Hardware:** 2 × AMD Instinct MI50 / Radeon Pro VII, Vega 20, gfx906, 16 GB VRAM each

This report covers Inkling 2 Mini and Qwen4 inference benchmarks, correctness checks, stability failures, memory limits, and rejected optimizations. Results from different engines and test methods are not combined into a single A/B comparison.

## 1. Test Environment

| Component | Value |
|---|---|
| GPU | 2 × MI50 / Radeon Pro VII, gfx906 |
| VRAM | 16,368 MiB per GPU, 32,736 MiB total |
| CPU | Intel Xeon E5-2680 v4, 14 cores / 28 threads |
| RAM / swap | 31 GiB / 46 GiB |
| OS / kernel | Omarchy Linux / `7.2.15-4-omarchy` |
| PCIe | 16.0 GT/s, x16 on both GPUs |
| Wave size / VMM | 64 / unavailable |
| Docker | `mixa3607/rocm-gfx906:7.14-complete` |
| Image digest | `sha256:2dfc7673bc16a68ad1b3b72d4e9ec9304f335f8a41c037143e58f1541538b3ae` |

Common build options:

```text
Release, GPU_TARGETS=gfx906
GGML_HIP=ON, GGML_HIP_GRAPHS=ON, GGML_HIP_RCCL=ON
GGML_HIP_FORCE_MMQ=ON, GGML_HIP_ROCWMMA_FATTN=OFF
LLAMA_CURL=OFF
```

PP means prompt processing. TG means token generation. Both are measured in tokens/s.

Two methods were used:

- `llama-bench`: controlled repetitions, usually `-p 512 -n 128`;
- real `llama-server` requests with `cache_prompt: false` and 128 generated tokens.

These methods are related but not interchangeable.

## 2. Models and Engines

### Inkling 2 Mini

```text
Model: Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf
Size: 17,478,094,496 bytes / 16.27 GiB
SHA-256: fb7d694750f9795beb72583fd5253b8c12998f241f9d67d4ab07a38d45afd46d
Parameters: 26.07B, 128 experts, 8 active

Engine: slop-g906, branch g906-try
HEAD: 49f12e52dc64a4db56102f3df82a76d08e8582c3
Base: slop.cpp fe738342866d4d9719ddeb0bc0c26229a380c7fa
Kernel patch SHA-256: a200067669e0962b1b9ddbed67b4d60dfd65397598e0d14dd6754b7c45ec1adc
```

The gfx906 kernel patch was byte-identical to the corresponding `G0ldd1/mi50-playground` patch.

### Qwen4

```text
Model: Qwen4-35B-A3B-heretic-Q4_K_M.gguf
Source: https://huggingface.co/aimeri/Qwen4-35B-A3B-heretic-GGUF
Size: 36,007,915,232 bytes / 33.52 GiB
SHA-256: 4faa453f7589ab35753340619415582ee3441ac4f89df02112aa2acec95753d7

Engine: clean ggml-org/llama.cpp
Commit: 15dd330d5529f7fbb158f2b0a9e93cec5fbcf548
```

The complete GGUF does not reside in VRAM: the large n-gram/Engram table uses lazy loading. Server prompt caching was disabled with `--cache-ram 0` to limit host RAM usage.

## 3. Inkling Configuration

Daily 64K profile:

```text
-sm tensor -ts 45/55 -fa on -np 1 -ub 512
-c 65536 -ctk f16 -ctv f16
GGML_CUDA_ALLREDUCE=internal
HIP Graphs enabled
MMVQ_PIPE unset
MMVQ_R automatic
```

Long-context profile:

```text
-sm tensor -ts 45/55 -fa on -np 1 -ub 256
-c 98304 -ctk f16 -ctv f16 --cache-ram 0
GGML_CUDA_ALLREDUCE=internal
```

The 128K Inkling launcher is experimental because of VRAM and thermal limits.

## 4. Inkling Correctness

### Backend tests

```bash
test-backend-ops test -o MUL_MAT -p "q4_K|q6_K"
```

Result: **206/206 supported tests passed**, exit 0. This does not cover every tensor type or prove whole-model bitwise equivalence.

### Perplexity

| Context / batch | Chunks | gfx906 ON | gfx906 OFF |
|---|---:|---:|---:|
| `-c 512 -b 512 -ub 512` | 20 | 4.1428 ± 0.13047 | 4.1428 ± 0.13047 |
| `-c 512 -b 1 -ub 1` | 4 | 4.5651 ± 0.30253 | 4.5576 ± 0.30143 |

The small batch-1 difference requires further numerical checks.

### MMVQ diagnostic fix

Two independent problems were found:

1. A shared `check_buf` caused a multi-GPU memory fault.
2. `hipStreamSynchronize` in check mode failed during HIP Graph capture.

The isolated fix uses per-device, thread-local scratch storage:

```text
Commit: d9701d3 ggml-cuda: make gfx906 MMVQ check multi-GPU safe
Patch: patches/check-buf-per-device.patch
```

Final control run with graphs disabled:

```text
100 comparisons
max |diff| = 1.907e-06
BAD = 0
exit = 0
```

Check mode is a correctness test, not a performance benchmark.

## 5. Inkling Performance A/B

### Short decode

| Experiment | Result | Decision |
|---|---:|---|
| HIP Graphs ON | **65.22 ± 0.58 TG** | Keep |
| HIP Graphs OFF | 58.56 ± 0.31 TG | Approximately 11.4% slower |
| AllReduce `internal` | **65.22 ± 0.58 TG** | Keep |
| AllReduce default | 59.67 ± 1.10 TG | Approximately 9.3% slower |
| All gfx906 components ON | **65.22 ± 0.58 TG** | Keep |
| MMVQ/MX/QCACHE/NORMQ OFF | 62.37 ± 0.50 TG | Full patch contribution ≈4.5% |
| MMVQ OFF | 63.05 ± 0.51 TG | Main visible component contribution |
| MX OFF | 65.36 ± 0.58 TG | Within noise |
| QCACHE OFF | 65.17 ± 0.55 TG | Within noise |
| NORMQ OFF | 65.42 ± 0.52 TG | Within noise |

### KV cache at depth 53,248

| KV type | TG |
|---|---:|
| F16 | **48.16 ± 0.87** |
| Q8_0 | 31.16 ± 0.71 |

Q8_0 KV was approximately **35% slower**. It is a memory option, not a decode optimization for this attention path.

### Other rejected settings

| Setting | TG | Decision |
|---|---:|---|
| `MMVQ_PIPE` default | **65.22 ± 0.58** | Keep default |
| `MMVQ_PIPE=2` | 58.07 ± 0.90 | Reject |
| `MMVQ_PIPE=4` | 62.66 ± 0.48 | Reject |
| `MMVQ_PIPE=8` | 61.18 ± 2.23 | Reject |
| Tensor split 45/55 | ≈65.2–65.6 | Keep |
| Tensor split 40/60 | 64.37 ± 0.44 | Reject |
| Tensor split 50/50 | 65.64 ± 0.54 | No robust improvement |

`MMVQ_R=2` initially appeared faster, but interleaved A/B/B/A testing showed only about **0.5%**, within run-to-run noise. Automatic `pick_r` remains selected.

## 6. Inkling Server Benchmarks

Daily 64K profile, F16 KV, `ub512`:

| Prompt tokens | PP | TG |
|---|---:|---:|
| 43 | 31.1 cold; 128.3/128.9 warm | Mean ≈63.0 |
| 13,252 | Mean 915.2 | Mean 54.0 |
| 52,930 | Mean 745.9 | Mean 44.9 |
| 60,478 | 718.4 | 44.9 |

Peak VRAM during this phase: **13,783 / 14,838 MiB**. Junction temperature reached **100°C** on card0 during the longest daily-profile request.

Long F16 profile, `ub256`:

| Prompt tokens | PP | TG | Result |
|---|---:|---:|---|
| 92,591 | **520.9** | **38.8** | Completed |
| Approximately 128K | Not available | Not available | Stopped by thermal watchdog |

At 92K, VRAM peaked at **15,642 MiB on card0** and **16,351/16,368 MiB on card1**. The next long run reached **105°C** and was stopped deliberately. No completed Inkling 128K result is claimed.

**Recommended limits:** 64K for daily use, 96K for long-context use. Inkling 128K is experimental only.

## 7. Qwen4 Configuration and Stability

Working runtime settings:

```text
-sm tensor -ts 50/50 -fa on -np 1
-ctk f16 -ctv f16 --cache-ram 0
GGML_CUDA_ALLREDUCE=internal
GGML_CUDA_DISABLE_GRAPHS=1
```

The verified 32K server launcher uses `ub256`; the best benchmark profile uses `ub1024`.

### Stability failures

- Clean Qwen4 with graphs enabled passed one short smoke test but later failed with `GPU Hang`.
- The generic gfx906 patch also failed with `GPU Hang` when graphs were enabled.
- Default AllReduce produced a GPU Hang during Qwen4 testing.
- One GPU Hang coincided with a Hyprland crash. Hyprland was restarted successfully with its normal configuration.

**Do not enable HIP Graphs or default AllReduce for the current Qwen4 dual-GPU setup.**

### Generic gfx906 patch versus clean engine

Both used graphs OFF, internal AllReduce, `ub256`, depths 0/8K, three repetitions:

| Engine | PP 0K | TG 0K | PP 8K | TG 8K |
|---|---:|---:|---:|---:|
| Clean `15dd330` | 764.10 ± 179.35 | **53.93 ± 0.39** | **839.39 ± 1.42** | **50.00 ± 0.21** |
| Patched gfx906 | 671.03 ± 193.00 | 51.02 ± 0.37 | 552.18 ± 4.86 | 48.74 ± 0.32 |

The patched engine was slower and is rejected for Qwen4. Short PP has high variance and is not a strong standalone claim.

## 8. Qwen4 Microbatch Selection

| Microbatch | PP 0K | TG 0K | PP 8K | TG 8K |
|---|---:|---:|---:|---:|
| 256 | 764.10 ± 179.35 | 53.93 ± 0.39 | 839.39 ± 1.42 | 50.00 ± 0.21 |
| **1024** | **1217.77 ± 30.59** | **55.49 ± 0.49** | **1079.86 ± 57.79** | **50.43 ± 0.10** |
| 2048 | 1255.02 ± 1.74 | 55.40 ± 0.39 | 1084.64 ± 58.74 | 50.08 ± 0.12 |

`ub2048` added only about 3% to short PP over `ub1024`, did not improve TG, and increased VRAM to **13,581/13,812 MiB**. **`ub1024` is the best balance.**

## 9. Qwen4 Long-Context Results

Clean engine, F16 KV, `ub1024`, graphs OFF, internal AllReduce:

| Depth | PP | TG | Peak VRAM card0/card1 |
|---|---:|---:|---:|
| 0K | **1217.77 ± 30.59** | **55.49 ± 0.49** | See microbatch runs |
| 8K | **1079.86 ± 57.79** | **50.43 ± 0.10** | See microbatch runs |
| 32K | 636.32 ± 21.86 | 46.25 ± 0.04 | 13,396 / 13,626 MiB |
| 64K | 650.57 ± 28.66 | 44.46 ± 0.08 | 13,396 / 13,626 MiB |
| 128K | 629.99 ± 14.08 | 41.12 ± 0.09 | 14,389 / 14,622 MiB |

The 128K run completed successfully with exit 0. Junction temperatures peaked at **79/76°C**. No contexts above 128K were tested.

## 10. Qwen4 Q8 KV at 128K

Q8 used one repetition, so its `±0.00` is not a stability estimate.

| KV | PP | TG | Peak VRAM card0/card1 |
|---|---:|---:|---:|
| F16 | 629.99 ± 14.08 | **41.12 ± 0.09** | 14,389 / 14,622 MiB |
| Q8_0/Q8_0 | **810.66 ± 0.00** | 27.17 ± 0.00 | **13,495 / 13,727 MiB** |
| Difference | **+28.7%** | **−33.9%** | About 0.9 GiB saved per GPU |

Use F16 for normal decode. Q8 KV is useful only when VRAM savings or long-prompt PP matters more than generation speed.

## 11. Inkling versus Qwen4

| Result | Inkling | Qwen4 |
|---|---:|---:|
| Best short `llama-bench` TG | **65.22 ± 0.58** | 55.49 ± 0.49 |
| TG around 53–64K | 44.9 server TG at 52,930 tokens | 44.46 benchmark TG at 65,536 depth |
| Long-context outcome | 38.8 TG at 92,591 tokens; 128K not completed | **41.12 TG at 131,072 depth; completed** |

Inkling is approximately **17.5% faster than Qwen4 in the short decode test**. Qwen4 demonstrated better completed long-context scaling, but the different models and test methods prevent a strict universal ranking.

## 12. Current Status and Next Steps

Confirmed:

- Inkling daily 64K and long 96K profiles.
- Qwen4 clean upstream, F16 KV, `ub1024`, graphs OFF, internal AllReduce.
- Qwen4 completed 128K with 41.12 TG.
- A narrow multi-GPU MMVQ diagnostic fix with passing numerical control.

Rejected:

- Q8 KV as a decode-speed optimization.
- `MMVQ_PIPE=2/4/8` and forced `MMVQ_R=2`.
- Generic gfx906 MMVQ patch for Qwen4.
- HIP Graphs and default AllReduce for Qwen4.
- `ub2048` as the default Qwen4 microbatch.

Prepared but **not benchmarked**:

- Qwen4 MTP Q8_0 draft head.
- gfx906 D=256 split-KV attention PR #33449.
- Newer Vega20 verify and MTP commits.

Before publishing the full source fork:

- verify a clean clone and build;
- preserve complete source history and third-party notices;
- review tracked and untracked files;
- extend numerical and long-context testing.

## 13. Reproduction Files

- [Inkling validation details](inkling-validation.md)
- [Inkling exact configuration](inkling-config.md)
- [Upstream and license audit](upstream-audit.md)
- [MMVQ diagnostic patch](../patches/check-buf-per-device.patch)
- [Benchmark and launch scripts](../scripts/)
- [Third-party notices](../NOTICE.md)

Model files, binaries, credentials, raw session history, and the unaudited full `slop-g906` source tree are intentionally excluded from this repository.
