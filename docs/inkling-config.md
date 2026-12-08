# Inkling Configuration and Context Results

**Date:** 2026-12-06

## Model and Engine

```text
Model: Inkling-2-Mini-UNCENSORED-Q4_K_M.gguf
Size: 17,478,094,496 bytes / 16.27 GiB
SHA-256: fb7d694750f9795beb72583fd5253b8c12998f241f9d67d4ab07a38d45afd46d
Parameters: 26.07B, 128 experts, 8 active

Engine: slop-g906, branch g906-try
HEAD: 49f12e52dc64a4db56102f3df82a76d08e8582c3
Base: slop.cpp fe738342866d4d9719ddeb0bc0c26229a380c7fa
llama-server SHA-256: ee52151d49fd569b263033e80d5083e5da517f68d2c0dcadbf119e41dfd0ba45
```

Build: Release, gfx906, HIP/ROCm, HIP Graphs, RCCL, FORCE_MMQ, ROCWMMA_FATTN=OFF, LLAMA_CURL=OFF.

## Host

- 2 × AMD MI50 / Radeon Pro VII, 16,368 MiB each, gfx906, wave64.
- VMM unavailable; both PCIe links at 16.0 GT/s x16.
- Intel Xeon E5-2680 v4, 14 cores / 28 threads.
- 31 GiB RAM, 46 GiB swap.
- Omarchy Linux, kernel `7.2.15-4-omarchy`.
- Docker `mixa3607/rocm-gfx906:7.14-complete`.
- Power cap recorded during these tests: 190 W per GPU. Telemetry peaks above the cap were observed without assigning a cause.

## Runtime

```text
-sm tensor -ts 45/55 -fa on -np 1
-ctk f16 -ctv f16
GGML_CUDA_ALLREDUCE=internal
HIP Graphs enabled
```

Daily profile: `-c 65536 -ub 512`.

```text
Model buffer: 8632.58 MiB
Full KV: 2048.00 MiB
SWA KV: 240.00 MiB
Compute buffer: 1794.75 MiB
Host compute: 140.02 MiB
```

Long profile: `-c 131072 -ub 256 --cache-ram 0`.

```text
Full KV: 4096.00 MiB
SWA KV: 200.00 MiB
Compute buffer: 1729.24 MiB
Host compute: 133.76 MiB
```

The API is published only on loopback with `-p 127.0.0.1:8080:8080`.

## Real Server Results

Requests used `cache_prompt: false` and 128 generated tokens.

| Prompt tokens | PP tok/s | TG tok/s |
|---|---:|---:|
| 43 | 31.1 cold; 128.3/128.9 warm | Mean ≈63.0 |
| 13,252 | Mean 915.2 | Mean 54.0 |
| 52,930 | Mean 745.9 | Mean 44.9 |
| 60,478 | 718.4 | 44.9 |

Daily-phase peak VRAM: **13,783 MiB card0**, **14,838 MiB card1**. Junction reached 100°C on card0 during the 60K request.

Long F16 profile:

| Prompt tokens | PP tok/s | TG tok/s | Result |
|---|---:|---:|---|
| 92,591 | **520.9** | **38.8** | Completed |
| Approximately 128K | Not available | Not available | Thermal watchdog stopped the run |

At 92K, card0 peaked at 15,642 MiB and 99°C; card1 reached 16,351/16,368 MiB and 88°C. The following long run reached 105°C and was stopped deliberately. No completed 128K PP/TG is claimed.

## Recommended Limits

- **64K:** daily high-speed profile.
- **96K:** recommended long-context launcher.
- **128K:** experimental only, with nearly exhausted VRAM and a demonstrated thermal limit.
- **Q8 KV:** memory option only; it was approximately 35% slower than F16 in the tested decode path.

## Launchers

```bash
bash scripts/run-vega-forge-best.sh
bash scripts/run-vega-forge-long96k.sh
bash scripts/run-vega-forge-max128k.sh
```

The last command is experimental and prints a VRAM/thermal warning. Source scripts are provided in `scripts/` with their original defaults; review paths and resource limits before use.
