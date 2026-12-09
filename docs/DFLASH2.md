# Qwen4 DFlash2 on 2x MI50

## Current production profile

- Target: Qwen4-35B-A3B Heretic Q4_K_M, 36,007,915,232 bytes.
- Engine: `sixvolts/llamacpp-gfx906-furnace`, base `9e48825174260fe90190fbfeb80db46e024bcfe9`, PLE pipeline and Qwen4 DFlash2 ATTN_MIX capture.
- DFlash2: Q8_0, 431,124,128 bytes, SHA-256 `69afd6e2e61e7efa6010f55a8ada5892e9d46b8f8d9e9b72554b127501dfbbe9`.
- Draft device: `ROCm1`; `n_max=3`; `p_min=0`; adaptive selection disabled.
- Layer split, Flash Attention, F16 KV, batch 2048, microbatch 1024, one slot.
- Context window: 139392 tokens, rounded by the engine to 139520.
- OpenAI-compatible API with authentication, Web UI, `/metrics`, and an enabled user service.

The production smoke request returned 128 tokens at **104.69 TG tok/s**, with `88/117` accepted draft tokens.

## Optional Russian Fix LoRA

The deployment launcher accepts `LORA_FILE` for the Apache-2.0 [Russian Fix LoRA](https://huggingface.co/0xHgageface/Qwen4-35B-A3B-Russian-Fix-LoRA). The adapter targets CJK and unintended English leakage in Russian output and is enabled only when explicitly configured. It is not included in the measured production profile above, and its effects on output quality, DFlash2 acceptance, and throughput on this system remain unverified.

## Depth benchmark

One run per shape. PP512 and PP8192 use deterministic synthetic token IDs. TG128 uses natural technical text. `cache_n=0` confirms that no prompt cache was reused. Acceptance is workload-specific and is not a universal accuracy estimate.

| Depth | KV | PP512 tok/s | PP8192 tok/s | TG128 tok/s | Acceptance |
|---:|---|---:|---:|---:|---:|
| 0 | F16 | 490.45 | 700.89 | **113.62** | 85.0% |
| 8K | F16 | 719.41 | 713.10 | **121.42** | 100.0% |
| 16K | F16 | 721.45 | 715.18 | **105.91** | 83.3% |
| 32K | F16 | 718.61 | 713.11 | **88.83** | 65.6% |
| 64K | F16 | 709.40 | 705.23 | **89.88** | 69.9% |
| 128K | F16 | 688.25 | 684.88 | **72.98** | 58.4% |

Earlier plain Furnace and MTP1 tables use different runners and prompts. They are reference points, not a controlled same-prompt A/B. MTP1 reached OOM at 128K; DFlash2 completed it.

![DFlash2 PP and TG by context](../assets/qwen4-dflash2-context.svg)

## F16 versus Q8_0 KV at 128K

The same DFlash2 configuration and prompts were used for both rows.

| KV | PP512 tok/s | PP8192 tok/s | TG128 tok/s | Acceptance | GPU0 VRAM | GPU1 VRAM |
|---|---:|---:|---:|---:|---:|---:|
| Q8_0 | 450.40 | 437.23 | 56.58 | **66.1%** | 14.31 GiB | 14.67 GiB |
| F16 | **688.25** | **684.88** | **72.98** | 58.4% | 14.80 GiB | 15.16 GiB |

F16 improved PP512 by **52.8%**, PP8192 by **56.6%**, and TG128 by **29.0%** despite lower draft acceptance. Q8_0 remains useful when VRAM savings matter more than throughput.

![F16 versus Q8 KV at 128K](../assets/qwen4-dflash2-kv-128k.svg)

## Short configuration sweep

The best balanced profile was K=3 on `ROCm1`. K=6 was slightly faster on code but substantially slower on prose.

| Configuration | Code TG | Prose TG | Repetitive-code TG |
|---|---:|---:|---:|
| **K3 + ROCm1** | **106.98** | **77.64** | **120.47** |
| K4 + ROCm1 | 106.24 | 68.21 | 114.97 |
| K5 + ROCm1 | 107.84 | 66.23 | 112.52 |
| K6 + ROCm1 | **108.38** | 59.43 | 108.89 |
| Adaptive cap 7 + ROCm1 | 102.10 | 73.14 | not measured |
| Q4_K_M + ROCm1 | 98.11 | 70.60 | 110.47 |
| MXFP4 + ROCm1 | 96.84 | 68.02 | 104.37 |

![DFlash2 K sweep](../assets/qwen4-dflash2-sweep.svg)

Q8_0 outperformed Q4_K_M and MXFP4 in this setup. Host feature copies did not improve performance. Fixed K=7 helped code but hurt prose. The tested n-gram/DFlash2 combinations were slower and changed the repetitive-prompt greedy output, so they are rejected.

## Context limit

F16 at 128K left approximately `0.83 GiB` on the limiting card. At roughly 10 KiB of F16 KV per token per card, the theoretical window is about 225K tokens. A practical estimate is **192K**, with 200K requiring a dedicated fit test. Only 128K is measured.

## Maya comparison

Project Maya `v1.2.7` (`b416f306a0f9167db85a8420e43949cfa6317080`) built successfully for gfx906 and loaded Heretic with layer split on both MI50s. It produced a valid answer, but the same code prompt reached only **29.5 TG tok/s**. Auto-calibration disabled drafting because it changed a greedy answer. Maya is not the selected engine for this deployment.

## Reproducibility and limits

The machine-readable tables are in `results/qwen4-dflash2-*.csv` and `results/qwen4-dflash2-*.json`. The standalone capture patch is `patches/qwen4-dflash2-attn-mix.patch`. No model files, private addresses, API keys, compiled binaries, or raw service logs are published.

These are short experimental measurements, not a full numerical certification or a long-duration stability test. The production service and its launch script are separate from the evidence repository.
