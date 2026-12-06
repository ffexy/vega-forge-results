# VEGA FORGE — confirmed Inkling configuration and full-context benchmark

Date: 2026-12-06

## 1. Exact software configuration

- Project: VEGA FORGE
- Engine: `slop-g906`
- Branch: `g906-try`
- Commit: `49f12e52dc64a4db56102f3df82a76d08e8582c3`
- Base: `slop.cpp fe738342866d4d9719ddeb0bc0c26229a380c7fa`
- Working tree: no tracked changes; untracked `gfx906-kernels-ec3dac2.patch`
- Patch SHA-256: `a200067669e0962b1b9ddbed67b4d60dfd65397598e0d14dd6754b7c45ec1adc`
- The patch is byte-identical to the corresponding `G0ldd1/mi50-playground` file.
- `llama-server` SHA-256: `ee52151d49fd569b263033e80d5083e5da517f68d2c0dcadbf119e41dfd0ba45`

### Build

- Build type: `Release`
- GPU target: `gfx906`
- Backend: HIP/ROCm
- `GGML_HIP_GRAPHS=ON`
- `GGML_HIP_RCCL=ON`
- `GGML_HIP_FORCE_MMQ=ON`
- `GGML_HIP_ROCWMMA_FATTN=OFF`
- `LLAMA_CURL=OFF`
- Docker image: `mixa3607/rocm-gfx906:7.14-complete`
- Image digest: `sha256:2dfc7673bc16a68ad1b3b72d4e9ec9304f335f8a41c037143e58f1541538b3ae`

## 2. Model

- File: `/home/ffexy/inkling/Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf`
- Size: `17,478,094,496 bytes`, 16.27 GiB
- Parameters: 26.07B
- Quantization: Q4_K_M / Q4_K Medium
- Architecture: `inkling2_loop`
- Experts: 128 total, 8 active
- SHA-256: `fb7d694750f9795beb72583fd5253b8c12998f241f9d67d4ab07a38d45afd46d`

## 3. Hardware and host

- GPU: 2 × AMD Instinct MI50 / Radeon Pro VII, Vega 20, gfx906
- VRAM: 16368 MiB per GPU, 32736 MiB total
- Wave size: 64
- VMM: unavailable in the current backend
- PCIe: both GPUs at 16.0 GT/s, x16, matching their maximum link capability
- CPU: Intel Xeon E5-2680 v4, 14 cores / 28 threads
- RAM: 31 GiB
- Swap: 46 GiB
- OS: Omarchy
- Kernel: `7.2.15-4-omarchy`
- Power cap during these tests: 190 W per GPU
- Power telemetry peaks above the nominal cap were observed; no causal conclusion is drawn from that discrepancy

## 4. Runtime configuration

Common environment:

```bash
HSA_OVERRIDE_GFX_VERSION=9.0.6
GGML_CUDA_ALLREDUCE=internal
LD_LIBRARY_PATH=/src/build-906/bin
```

Common server parameters:

```text
-sm tensor -ts 45/55 -fa on -np 1
-ctk f16 -ctv f16
--jinja --host 0.0.0.0 --port 8080
```

Docker publishes the port only on loopback:

```text
-p 127.0.0.1:8080:8080
```

HIP Graphs are enabled. `GGML_G906_MMVQ_PIPE` and `GGML_G906_MMVQ_R` are unset; automatic defaults are used.

### Daily high-speed profile

```text
-c 65536 -ub 512
```

Server log:

- `n_ctx = 65536`
- `n_batch = 2048`
- `n_ubatch = 512`
- `Meta() model buffer = 8632.58 MiB`
- Full KV: `Meta() KV buffer = 2048.00 MiB`
- SWA KV: `Meta() KV buffer = 240.00 MiB`
- `Meta() compute buffer = 1794.75 MiB`
- Host compute buffer: `140.02 MiB`
- Slots: 1, `kv_unified = false`

### Long-context profile

```text
-c 131072 -ub 256 --cache-ram 0
```

Server log:

- `n_ctx = 131072`
- `n_batch = 2048`
- `n_ubatch = 256`
- Full KV: `Meta() KV buffer = 4096.00 MiB`
- SWA KV: `Meta() KV buffer = 200.00 MiB`
- `Meta() compute buffer = 1729.24 MiB`
- Host compute buffer: `133.76 MiB`

## 5. Benchmark results

Requests used the existing `depth.py` generator with `cache_prompt: false` and 128 generated tokens. PP is prompt processing; TG is generation.

### Daily 64K profile, F16, ubatch 512

| Actual prompt tokens | PP tok/s | TG tok/s | Notes |
|---:|---:|---:|---|
| 43 | 31.1 cold; 128.3 / 128.9 warm | 62.7 / 63.2 / 63.2 | Mean TG ≈ **63.0** |
| 13,252 | 913.4 / 916.9 | 54.1 / 53.9 | Mean **915.2 PP / 54.0 TG** |
| 52,930 | 748.0 / 743.7 | 45.0 / 44.8 | Mean **745.9 PP / 44.9 TG** |
| 60,478 | 718.4 | 44.9 | Largest request in the 64K profile |

Peak VRAM during the 64K phase:

- card0: **13,783 MiB**
- card1: **14,838 MiB**

Thermal observations:

- 13K peak junction: up to 74°C
- repeated 53K: up to 93°C on card0
- 60K: up to **100°C on card0**, 90°C on card1

### Long profile, F16, ubatch 256

| Actual prompt tokens | PP tok/s | TG tok/s | Result |
|---:|---:|---:|---|
| 92,591 | **520.9** | **38.8** | Completed |
| ~128K | not completed | not completed | Thermal watchdog stopped the benchmark at 105°C |

92K peak:

- card0: **15,642 MiB**, junction max 99°C
- card1: **16,351 / 16,368 MiB**, junction max 88°C

Only about 17 MiB remained on card1 at the 92K peak with the 128K allocation profile.

128K attempt:

- Server started and prompt processing began
- No OOM was observed before the abort
- card0 reached **105°C**
- The benchmark-only watchdog stopped the container
- No final PP/TG is claimed for 128K

## 6. Practical limits

### Performance / daily use

**64K is the recommended daily profile.** It gives the best PP/TG balance and retains more VRAM headroom than the 128K allocation profile.

### Long context

**96K is the recommended long-context launcher.** The 92K request completed successfully, and a 96K allocation leaves more headroom than the 128K profile.

### Absolute tested boundary

**128K F16 is an experimental boundary, not a stable daily profile.**

- VRAM is effectively exhausted on card1
- Full 128K generation did not complete on current cooling
- Larger F16 contexts were not attempted because there is no meaningful VRAM headroom

There are therefore two separate limits:

1. **Memory:** 128K allocation starts, but card1 is almost full.
2. **Sustained thermals:** 92K completes; 128K is stopped at 105°C on current cooling.

Q8_0 KV is not a speed solution here: at depth 53,248 it measured 31.16 tok/s versus 48.16 tok/s for F16, approximately 35% slower.

## 7. Quick server commands

### Recommended daily server — 64K

```bash
bash ~/run-vega-forge-best.sh
```

### Long-context server — 96K

```bash
bash ~/run-vega-forge-long96k.sh
```

### Experimental maximum — 128K

```bash
bash ~/run-vega-forge-max128k.sh
```

The 128K script prints a VRAM/thermal warning. It should not be used as the default production configuration.

## 8. Result artifacts

All logs, server output and sensor samples are under:

```text
/home/ffexy/vega-forge-results/slop-g906-49f12e5/full-context/
```

The benchmark runner is:

```text
/home/ffexy/vega-forge-results/slop-g906-49f12e5/context-bench.sh
```
