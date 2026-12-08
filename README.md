# VEGA FORGE — experimental results

Public, curated benchmark results and engineering notes for local LLM inference on **2 × AMD Instinct MI50 / Radeon Pro VII (Vega 20, gfx906, 16 GB VRAM each)**.

## Deploy Qwen4 on 2x MI50

The deployment source is separate from this evidence repository:

- **[VEGA FORGE engine](https://github.com/ffexy/vega-forge)** — Furnace source, Docker build, Qwen4 launcher, and systemd example.
- **[Full Furnace benchmark report](docs/VEGA-FORGE-QWEN4-FURNACE-2026-12-08.md)** — plain and MTP1 performance through 128K, numerical checks, and the actual context limit.
- **[PLE pipeline patch](patches/furnace-ple-pipeline.patch)** — the three-file engine change used by the current configuration.

For a deployment on two AMD MI50 GPUs, build from the engine repository and use this repository for configuration trade-offs and measured results.

## Main confirmed results

| Model / engine | Test | Result |
|---|---|---:|
| Inkling 2 Mini Q4_K_M / `slop-g906` | short `llama-bench` decode, HIP Graphs ON | **65.22 ± 0.58 TG tok/s** |
| Inkling / daily 64K server profile | 52,930 prompt tokens | **745.9 PP / 44.9 TG tok/s** |
| Inkling / long F16 server profile | 92,591 prompt tokens | **520.9 PP / 38.8 TG tok/s** |
| Qwen4-35B-A3B Heretic Q4_K_M / clean `llama.cpp` | short decode, `ub1024`, graphs OFF | **55.49 ± 0.49 TG tok/s** |
| Qwen4 / F16 KV | `llama-bench` at depth 131,072 | **629.99 PP / 41.12 TG tok/s** |
| Qwen4 / Q8_0 KV | one repetition at depth 131,072 | **810.66 PP / 27.17 TG tok/s** |
| Qwen4 / Furnace PLE | plain CLI at depth 0 / 131,072 | **578.36 / 473.75 PP512; 65.63 / 53.78 TG tok/s** |
| Qwen4 / Furnace + MTP1 | deterministic CLI at 96K / 128K | **693.2 PP / 64.1 TG; 128K OOM** |

PP means prompt processing; TG means token generation. `llama-bench` and real server requests are different methodologies and are not presented as one controlled A/B sample.

## Figures

![Qwen4 PP and TG by context](assets/qwen4-context.svg)

![Qwen4 F16 versus Q8 KV at 128K](assets/qwen4-kv-128k.svg)

![Furnace plain PP and TG by context](assets/qwen4-furnace-context.svg)

![Furnace MTP1 PP and TG by context](assets/qwen4-furnace-mtp-context.svg)

Additional figures: [Inkling server context](assets/inkling-server-context.svg) · [Qwen4 VRAM and temperature](assets/qwen4-memory.svg) · [Plain versus MTP1 decode](assets/qwen4-furnace-tg-comparison.svg)

## Read first

- **[Qwen4 Furnace full report, 2026-12-08](docs/VEGA-FORGE-QWEN4-FURNACE-2026-12-08.md)** — full 0–128K CLI matrix, MTP1, actual context limit, service verification and rejected optimizations.
- **[Complete engineering report, 2026-12-06](docs/VEGA-FORGE-2026-12-06.md)** — concise configuration, benchmarks, correctness checks, failures and limits.
- [Inkling validation and A/B tuning](docs/inkling-validation.md)
- [Inkling exact configuration and server context results](docs/inkling-config.md)
- [Pinned upstream and license audit](docs/upstream-audit.md)
- [MMVQ check per-device diagnostic patch](patches/check-buf-per-device.patch)

## Machine-readable results

The [`results/`](results/) directory contains CSV benchmark tables and a JSON hardware/model manifest with exact commits and SHA-256 hashes. Missing measurements are left empty rather than inferred.

The SVG figures are generated deterministically with Python standard-library code only:

```bash
python3 scripts/validate_results.py
python3 scripts/generate_plots.py --check
```

## Important findings

- HIP Graphs improved Inkling by approximately **11.4%**, but current Qwen4 multi-GPU runs produced **GPU Hang** with graphs enabled. The engines and configurations must not be conflated.
- `GGML_CUDA_ALLREDUCE=internal` improved the tested Inkling decode by approximately **9.3%**. It is also required by the current working Qwen4 configuration.
- Q8_0 KV reduced VRAM and increased Qwen4 PP at 128K, but reduced TG by **33.9%**. Inkling Q8 KV was approximately **35% slower** in the tested decode path.
- The isolated MMVQ diagnostic fix completed **100 comparisons**, with `max |diff| = 1.907e-06`, zero `BAD` markers and exit 0.
- Inkling completed a real 92K request, but the subsequent long run was stopped by the thermal watchdog at 105°C. Qwen4 completed its 128K `llama-bench` run with F16 KV.
- MTP and the D=256 attention patch were prepared but **not benchmarked**; no performance claims are made for them.

## Scripts

The `scripts/` directory contains the helpers used or prepared during the experiments. They require the documented model files, source trees, Docker image and AMD hardware. Review paths and resource limits before running them.

Current Qwen4 safety settings:

```bash
GGML_CUDA_ALLREDUCE=internal
GGML_CUDA_DISABLE_GRAPHS=1
```

Do not enable HIP Graphs for the current Qwen4 multi-GPU configuration. Do not treat the Inkling 128K launcher as a daily production profile.

## Provenance and licensing

Own VEGA FORGE documentation and scripts are provided under [MIT](LICENSE), copyright `ffexy`. Third-party code, patches, models and external measurements retain their original licenses and attribution; see [NOTICE.md](NOTICE.md).

The upstream `slop-g906` source history and clean-clone build verification remain a separate publication task. This repository intentionally publishes results and a narrow diagnostic patch rather than an unaudited full source snapshot.
