# VEGA FORGE

## **121+ TG tok/s on 2 × AMD Instinct MI50**

**Qwen4-35B-A3B with DFlash2 on Vega 20 / gfx906.** Deployment settings, measured PP/TG through 128K, machine-readable results, and reproducible figures.

| **121.42** | **120.47** | **104.69** | **72.98** |
|---:|---:|---:|---:|
| TG tok/s at 8K | repetitive-code TG tok/s | production smoke TG tok/s | TG tok/s at 128K, F16 KV |

**[Engine and quickstart](https://github.com/ffexy/vega-forge) · [DFlash2 report](docs/DFLASH2.md) · [Settings](#runtime-settings) · [Results](#speed) · [Data](results/)**

## Current configuration

| Component | Production setting |
|---|---|
| GPUs | 2 × AMD Instinct MI50 / Radeon Pro VII, gfx906, 16 GiB each |
| Target | Qwen4-35B-A3B Heretic Q4_K_M |
| Engine | Furnace `9e488251` + PLE pipeline + DFlash2 ATTN_MIX capture |
| Draft | DFlash2 Q8_0, `n_max=3`, `p_min=0`, `ROCm1` |
| Target layout | Layer split, both ROCm devices, Flash Attention |
| KV cache | **F16** |
| Context | 139392 tokens, rounded by the engine to 139520 |
| Batch | `2048`; microbatch `1024`; one slot |
| PLE | `-ot per_layer_token_embd=CPU` |
| API | OpenAI-compatible, authenticated, Web UI, `/metrics` |

Production smoke: **104.69 TG tok/s**, with `88/117` accepted draft tokens.

## Quickstart

### 1. Build the engine

Requirements: Docker and the AMD kernel driver with `/dev/kfd` and `/dev/dri`.

```bash
git clone https://github.com/ffexy/vega-forge.git
cd vega-forge
scripts/build.sh
```

### 2. Prepare the models

- [Heretic target GGUF](https://huggingface.co/aimeri/Qwen4-35B-A3B-heretic-GGUF)
- [DFlash2 checkpoint](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)
- [DFlash2 BF16 GGUF](https://huggingface.co/ponzles/Qwen4-35B-A3B-DFlash2-FP4-GGUF)

The measured Q8_0 draft was produced locally:

```bash
llama-quantize Qwen4-35B-A3B-DFlash2-BF16.gguf Qwen4-35B-A3B-DFlash2-Q8_0.gguf Q8_0
```

Place the target and DFlash2 files in the same directory. Models are not redistributed by this repository.

### 3. Start the server

```bash
export MODEL=/absolute/path/Qwen4-35B-A3B-heretic-Q4_K_M.gguf
export DFLASH2_FILE=/absolute/path/Qwen4-35B-A3B-DFlash2-Q8_0.gguf
export LLAMA_API_KEY='replace-with-a-long-random-key'
scripts/run-qwen4.sh
```

Endpoints on the local machine:

- Web UI: `http://127.0.0.1:18090/`
- OpenAI API: `http://127.0.0.1:18090/v1`
- Model ID: `qwen4-heretic`

For a private overlay address, set `VEGA_HOST` explicitly and keep it out of public configuration. Do not expose an unauthenticated listener.

## Runtime settings

These are the settings used by the current profile, not a generic llama.cpp example:

```bash
# Target
-ngl 99 -fa on -sm layer -dev ROCm0,ROCm1
-ot per_layer_token_embd=CPU
-c 139392 -b 2048 -ub 1024 -np 1
--cache-ram 2048 --jinja --alias qwen4-heretic --metrics

# DFlash2
-md Qwen4-35B-A3B-DFlash2-Q8_0.gguf
-ngld 99 -devd ROCm1
--spec-type draft-dflash2
--spec-draft-n-max 3
--spec-draft-p-min 0

# Environment
LLAMA_SPEC_NO_ADAPTIVE=1
```

The launcher exposes `CTX`, `DRAFT_DEVICE`, `DFLASH2_N_MAX`, `DFLASH2_P_MIN`, `BATCH`, `UBATCH`, `CACHE_RAM`, `VEGA_HOST`, and `PORT` as environment variables.

## Optional Russian Fix LoRA

The launcher also supports the Apache-2.0 [Russian Fix LoRA](https://huggingface.co/0xHgageface/Qwen4-35B-A3B-Russian-Fix-LoRA) for reducing CJK and unintended English leakage in Russian answers:

```bash
export LORA_FILE=/absolute/path/qwen4-35b-a3b-ru-fix.gguf
scripts/run-qwen4.sh
```

The adapter is optional and does not replace DFlash2. Local A/B on the same Ruby v2.0 prompt showed no decode cost: **131.2 and 135.4 TG tok/s with the adapter, 130.4 and 134.7 without**, and draft acceptance rose from 64.0% to 65.5%. With thinking off the Russian answer contains no English or CJK leakage; without the adapter the same prompt spent all 300 tokens on English reasoning. Data: [results/ruby-lora-ab.csv](results/ruby-lora-ab.csv), full write-up: [docs/RUBY-MTP-2026-12-10.md](docs/RUBY-MTP-2026-12-10.md#quality).

## Speed

One run per shape. PP uses deterministic synthetic token IDs; TG uses natural technical text. `cache_n=0`, so these are real full-prompt computations.

| Depth | KV | PP512 tok/s | PP8192 tok/s | TG128 tok/s | Acceptance |
|---:|---|---:|---:|---:|---:|
| 0 | F16 | 490.45 | 700.89 | **113.62** | 85.0% |
| 8K | F16 | 719.41 | 713.10 | **121.42** | 100.0% |
| 16K | F16 | 721.45 | 715.18 | **105.91** | 83.3% |
| 32K | F16 | 718.61 | 713.11 | **88.83** | 65.6% |
| 64K | F16 | 709.40 | 705.23 | **89.88** | 69.9% |
| 128K | F16 | 688.25 | 684.88 | **72.98** | 58.4% |

![DFlash2 PP and TG by context](assets/qwen4-dflash2-context.svg)

MTP1 reached OOM at 128K. DFlash2 completed the same depth with F16 KV. Earlier plain and MTP1 tables use different prompts and are not a strict same-prompt A/B.

## F16 or Q8_0 KV at 128K

Same target, draft, and prompts for both rows:

| KV | PP512 | PP8192 | TG128 | Acceptance | GPU0 / GPU1 VRAM |
|---|---:|---:|---:|---:|---|
| Q8_0 | 450.40 | 437.23 | 56.58 | **66.1%** | 14.31 / 14.67 GiB |
| F16 | **688.25** | **684.88** | **72.98** | 58.4% | 14.80 / 15.16 GiB |

**Use F16 for the current 128K profile.** It improved PP512 by 52.8%, PP8192 by 56.6%, and TG128 by 29.0%. Q8_0 remains an option when VRAM savings are more important.

![DFlash2 F16 versus Q8 KV at 128K](assets/qwen4-dflash2-kv-128k.svg)

## Ruby v2.0 (second engine, 2026-12-10)

The same two MI50 cards and the same Heretic target, running **Ruby v2.0** with the MTP head 1207 at depth 3 and gap 2,
`G9_MULTI=1` and the Russian Fix LoRA. Three TG samples per depth, PP from the warm runs, `cache_n=0`.

| Depth | PP512 tok/s | PP8192 tok/s | TG128 tok/s | Acceptance | Tokens per cycle |
|---:|---:|---:|---:|---:|---:|
| 0 | 1177.85 | 1911.95 | **130.20** | 66.7% | 3.00 |
| 8K | 937.05 | 1853.85 | **121.83** | 68.3% | 3.05 |
| 16K | 928.15 | 1838.85 | **127.40** | 70.7% | 3.12 |
| 32K | 910.25 | 1763.50 | **122.20** | 70.7% | 3.12 |
| 64K | 837.85 | 1699.35 | **116.50** | 70.7% | 3.12 |
| 128K | not measured | not measured | not measured | | |

![Ruby v2.0 PP and TG by context](assets/ruby-mtp-context.svg)

Decode modes at depth 0 on the same prompt: plain 74.97, MTP1 113.77, MTP3 with gap 2 130.20, DFlash2 K=3 98.87 TG tok/s.

![Ruby v2.0 decode modes](assets/ruby-modes.svg)

128K is refused by the fit check with the MTP head loaded: the limit is 107520 tokens at a 14 GB cap per card.
Full report: [docs/RUBY-MTP-2026-12-10.md](docs/RUBY-MTP-2026-12-10.md).

## Which options were tested

- **Best balanced profile:** K=3 on `ROCm1` — `106.98` code, `77.64` prose, `120.47` repetitive-code TG tok/s.
- **K=6:** the best code-only result at `108.38`, but only `59.43` on prose.
- **Adaptive cap 7:** useful when workload varies, but slower than the best fixed K in these short tests.
- **Q4_K_M and MXFP4 drafts:** slower than Q8_0 on this gfx906 setup.
- **n-gram + DFlash2:** slower and changed the repetitive-prompt greedy output; rejected.
- **Project Maya:** dual-MI50 layer split worked, but only `29.5 TG tok/s`; auto-calibration disabled drafting after a greedy mismatch.

The full K sweep and its figure are in [docs/DFLASH2.md](docs/DFLASH2.md).

## Service and monitoring

The engine repository includes a user-service example:

```bash
systemctl --user daemon-reload
systemctl --user enable --now vega-forge-qwen.service
loginctl enable-linger "$USER"
```

The current production service is `active` and `enabled`, with `Linger=yes`. Unauthorized `/v1/models` requests return `401`; `/health` and `/metrics` are available.

## Context and limitations

- Only **128K is measured**. A practical estimate is **192K**, with 200K requiring a dedicated fit test.
- These are short measurements, not a long-duration stability test or a full numerical certification.
- Acceptance depends on the prompt. Do not compare it across different benchmarks as if it were model accuracy.
- Raw logs, model files, API keys, private addresses, and compiled binaries are intentionally excluded.

## Documentation and data

- **[DFlash2 full report](docs/DFLASH2.md)** — settings, depth matrix, KV comparison, K sweep, Maya, and context estimate.
- **[Ruby v2.0 MTP3 report](docs/RUBY-MTP-2026-12-10.md)** — the second engine: depth matrix, decode modes, LoRA and sampling quality.
- **[Machine-readable results](results/)** — CSV/JSON tables and the hardware/model manifest.
- **[DFlash2 capture patch](patches/qwen4-dflash2-attn-mix.patch)** — standalone Qwen4 ATTN_MIX change.
- **[Ruby LoRA and DFlash2 patch](patches/ruby-lora-and-dflash2.patch)** — the runtime LoRA hook, the feature capture and the DFlash2 port on Ruby v2.0.
- **[Furnace full report](docs/VEGA-FORGE-QWEN4-FURNACE-2026-12-08.md)** — earlier plain and MTP1 results.
- **[Complete engineering report](docs/VEGA-FORGE-2026-12-06.md)** — earlier Inkling and Qwen4 experiments.

Validate the data and regenerate every figure with Python standard library only:

```bash
python3 scripts/validate_results.py
python3 scripts/generate_plots.py
python3 scripts/generate_plots.py --check
python3 scripts/check_public.py
```

<details>
<summary>Historical results</summary>

- [Inkling validation](docs/inkling-validation.md)
- [Inkling configuration](docs/inkling-config.md)
- [Upstream and license audit](docs/upstream-audit.md)
- [MMVQ diagnostic patch](patches/check-buf-per-device.patch)

Older figures remain in [`assets/`](assets/) but are not embedded here to keep the main page focused on the current deployment.

</details>

## License

Own VEGA FORGE documentation and scripts are provided under [MIT](LICENSE), copyright `ffexy`. Third-party code, models, patches, and measurements retain their original licenses and attribution; see [NOTICE.md](NOTICE.md).
