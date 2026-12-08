# Qwen4 Furnace on 2× MI50 16 GB — 2026-12-08

## Scope and provenance

This report documents the current experimental Qwen4 configuration on two AMD Instinct MI50 GPUs (Vega 20, gfx906, 16 GiB VRAM each), ROCm 7.14, and 32 GiB system RAM.

- Model: Qwen4-35B-A3B Heretic Q4_K_M, 36,007,915,232 bytes.
- Engine: [sixvolts/llamacpp-gfx906-furnace](https://github.com/sixvolts/llamacpp-gfx906-furnace) at `9e48825174260fe90190fbfeb80db46e024bcfe9`.
- Local change: [PLE pipeline patch](../patches/furnace-ple-pipeline.patch), 15 insertions and 1 deletion in three files.
- Runtime: layer split, `-ngl 99 -fa on`, `-b 2048 -ub 1024`, F16 KV, one slot, `per_layer_token_embd=CPU`.
- External Heretic Q8_0 MTP draft where explicitly stated.
- TurboPrefill: disabled.

The patch enables pipeline parallelism only when all tensor overrides are exactly `per_layer_token_embd=CPU`. Other overrides retain the original guard. Pipeline activation and greedy-output parity were observed directly.

## Standard CLI llama-bench

Each row is the mean of three measured samples. Explicit `-ts 20/21` allowed one model load for the full matrix instead of a GGUF reload for every fit operation.

| Depth | PP512 tok/s | PP8192 tok/s | TG128 tok/s |
|---:|---:|---:|---:|
| 0 | 578.36 | 572.88 | 65.63 |
| 8K | 532.34 | 546.71 | 62.33 |
| 16K | 527.59 | 542.86 | 61.70 |
| 32K | 517.83 | 533.78 | 59.83 |
| 64K | 502.24 | 518.33 | 57.35 |
| 128K | 473.75 | 490.02 | 53.78 |

All 18 JSON records completed successfully and each contains three samples. Peak sampled VRAM was 14.37 / 14.62 GiB. Maximum sampled temperatures were 69 / 79 °C.

Machine-readable data: [`results/qwen4-furnace-context.csv`](../results/qwen4-furnace-context.csv).

## CLI with MTP1

These runs used deterministic real-text prompts and fixed 128-token generation, not random-token `llama-bench` generation. Repetitions were 0/8/16/32K = 3, 64K = 2, 96K = 1, and 128K attempted once. `/clear` separated prompts.

| Depth | Mean PP tok/s | Mean TG tok/s | Result |
|---:|---:|---:|---|
| 0K | 161.83 | 77.87 | PASS, 3 runs; short-prompt PP is not a long-prefill metric |
| 8K | 691.63 | 70.73 | PASS, 3 runs |
| 16K | 705.50 | 70.03 | PASS, 3 runs |
| 32K | 709.03 | 70.17 | PASS, 3 runs |
| 64K | 699.20 | 66.25 | PASS, 2 runs |
| 96K | 693.20 | 64.10 | PASS, 1 run |
| 128K | — | — | ROCm OOM on device 1 in the MTP draft process |

The exact 128K attempt used `ctx=131072` and a 130848-token prompt. Token-count space was sufficient, but the compute allocation exceeded available VRAM.

Machine-readable data: [`results/qwen4-furnace-mtp-context.csv`](../results/qwen4-furnace-mtp-context.csv).

## Actual context limits

- GGUF training-context metadata: **1,048,576 tokens**.
- Plain Furnace: **131072 tokens verified**.
- MTP1 with a nearly full prompt: **98304 tokens verified**.
- MTP1 at 131072: **confirmed OOM**.
- Selected persistent service configuration: **96K + MTP1**.

Linear KV extrapolations are not operational guarantees. Compute-buffer peaks and fragmentation can produce an earlier OOM.

## Rejected `-ub 2048` as a general default

An isolated synthetic PP8192 result of about 818 tok/s reproduced twice. It was not a general improvement:

| Test | `-ub 1024` | `-ub 2048` |
|---|---:|---:|
| Matched-order PP8192 | 574.21 | 567.97 |
| Matched-order TG128 | 65.67 | 61.84 |
| Real-text 2048-token PP | 590.20 | 484.16 |

The microbatch also regressed decode by 5.8% in the matched-order run. `llama-bench` test order changes global random-token generation and can affect MoE routing, so isolated and full-matrix results must not be presented as equivalent.

## MTP and prompt-cache findings

The separate five-prompt MTP suite produced these mean TG values:

| Configuration | Mean TG tok/s | Acceptance |
|---|---:|---:|
| Plain | 63.68 | — |
| MTP1 | 74.07 | 76.1% |
| MTP2 | 74.24 | 53.8% |
| MTP3 | 68.66 | 38.2% |

MTP1 is the general-purpose profile. MTP2 was better for code/math but weaker for prose. MTP3 and higher `p_min` were rejected for this workload.

For an A → B → A test with a 4037-token prompt A, returning to A took 7018 ms with cache disabled and 53.95 ms with a 2048 MiB prompt cache. This is a repeated-prefix optimization, not a cold-prefill or decode speedup.

A full ROCm0/ROCm1 `DRAFT_DEVICE` A/B was not completed and no placement winner is claimed.

## Numerical checks

The limited Furnace PLE cross-engine prefill check passed:

- 1023 scored positions;
- mean KLD: 0.000066 ± 0.000011;
- same-top: 100%;
- baseline, PLE, and `-ub 2048` produced identical fixed greedy text.

This is a limited numerical check, not whole-model quality certification across datasets, depths, sampling modes, or MTP configurations.

## Service verification

The built-in Furnace Web UI and OpenAI-compatible API were verified on both the server and a separate client through the private overlay network.

- Selected profile: 96K + MTP1.
- Model alias: `qwen4-heretic`.
- Mandatory bearer authentication: unauthorized model listing returns 401.
- `/metrics` is enabled and exposes prompt/decode throughput and draft-acceptance counters.
- Pipeline activation and a real authenticated chat were confirmed.
- User-systemd service is enabled and active; `Linger=yes` was verified for boot-before-login startup.

The actual private address and API key are intentionally excluded. No reboot request is included in this report.

## Failures retained for reproducibility

- Full 128K with MTP1 reached ROCm OOM on device 1.
- A TurboPrefill output experiment reached replay failure with status −1 and was reverted.
- The first KLD attempt used too few tokens and produced an empty 12-byte header; the corrected test passed.
- A UI verification request initially returned 415 because the Python client did not advertise gzip support. A browser-compatible request passed.
- The interactive CLI harness initially missed `--simple-io` and Docker `-i`; both are required for piped multi-prompt runs.
- No overtemperature event occurred in the full plain CLI matrix.

## Related files

- [Plain PP/TG figure](../assets/qwen4-furnace-context.svg)
- [MTP1 PP/TG figure](../assets/qwen4-furnace-mtp-context.svg)
- [Plain versus MTP1 decode figure](../assets/qwen4-furnace-tg-comparison.svg)
- [PLE pipeline patch](../patches/furnace-ple-pipeline.patch)
- [Plain CLI CSV](../results/qwen4-furnace-context.csv)
- [MTP CLI CSV](../results/qwen4-furnace-mtp-context.csv)
- [Third-party notices](../NOTICE.md)

No model binaries, compiled engine binaries, credentials, private network addresses, raw session history, or large raw logs are published.
