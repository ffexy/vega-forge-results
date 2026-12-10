# Third-party notices and provenance

## Own materials

VEGA FORGE documentation, scripts and original engineering notes in this repository are copyright (c) 2026 ffexy and distributed under the MIT License in `LICENSE`.

## `slop.cpp` / ggml / llama.cpp

The diagnostic patch in `patches/check-buf-per-device.patch` modifies the gfx906 MMVQ checking code in a `slop-g906` tree based on:

- `thejacer/slop.cpp`, base commit `fe738342866d4d9719ddeb0bc0c26229a380c7fa`;
- `ggml-org/llama.cpp` / ggml;
- gfx906 work distributed through `G0ldd1/mi50-playground`.

The audited root licenses are MIT. Preserve the following upstream copyright notices where applicable:

```text
Copyright (c) 2023-2026 The ggml authors
Copyright (c) 2026 Peasant Smith and the Project Maya contributors
Copyright (c) 2026 Niko1221 and the Strata contributors
```

Pinned license sources:

- https://github.com/thejacer/slop.cpp/blob/fe738342866d4d9719ddeb0bc0c26229a380c7fa/LICENSE
- https://github.com/G0ldd1/mi50-playground/blob/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78/LICENSE
- https://github.com/ggml-org/llama.cpp/blob/489b7443e8611f256bef3bdd0d3344ec4510060d/LICENSE

The full upstream source code is not redistributed by this results repository. The local Inkling experiment used `slop-g906` HEAD `49f12e52dc64a4db56102f3df82a76d08e8582c3` and patch SHA-256 `a200067669e0962b1b9ddbed67b4d60dfd65397598e0d14dd6754b7c45ec1adc`.

## Qwen4 clean engine

Qwen4 benchmarks used clean `ggml-org/llama.cpp` source commit:

```text
15dd330d5529f7fbb158f2b0a9e93cec5fbcf548
```

Source: https://github.com/ggml-org/llama.cpp/commit/15dd330d5529f7fbb158f2b0a9e93cec5fbcf548

## Furnace Qwen4 engine

The 2026-12-08 Qwen4 experiments use `sixvolts/llamacpp-gfx906-furnace`, base commit `9e48825174260fe90190fbfeb80db46e024bcfe9`, with the local PLE pipeline patch in `patches/furnace-ple-pipeline.patch`.

Upstream: https://github.com/sixvolts/llamacpp-gfx906-furnace

The upstream project and its underlying `ggml-org/llama.cpp` code are distributed under the MIT License. Preserve the following notice where applicable:

```text
Copyright (c) 2023-2026 The ggml authors
```

The full Furnace source tree is not redistributed in this results repository.

## Ruby v2.0 engine and the MTP head

The 2026-12-10 Ruby experiments use `G0ldd1/ruby-gfx906`, tag `v2.0`, head `d79bf97`, MIT License, Copyright (c) 2026 G0ldd1.
The full source tree is not redistributed in this results repository.

The MTP head `mtp-Qwen4-35B-A3B-1207-Q8_0.gguf` (915,170,816 bytes, sha256 `da9dd83a653cb3cc92aa60e8dee2feacc6ac3ea6204912f5480c2b093f8ae265`)
holds the `blk.40` MTP block of [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), commit `e45bb9529f2e`
("Update MTP weights"), converted to Q8_0. Licence: Apache-2.0, as the Qwen model. It is not redistributed here.

## Models

Model files are not included and are not relicensed by this repository.

- Inkling 2 Mini UNCENSORED: model metadata reports Apache-2.0.
- Qwen4-35B-A3B Heretic GGUF: https://huggingface.co/aimeri/Qwen4-35B-A3B-heretic-GGUF — Apache-2.0, based on Qwen/Qwen4-35B-A3B and Heretic v2.1.0.

Model cards and their authors' measurements are identified as external evidence, not independent VEGA FORGE quality evaluations.

## ROCm and Docker

Experiments used `mixa3607/rocm-gfx906:7.14-complete`, digest:

```text
sha256:2dfc7673bc16a68ad1b3b72d4e9ec9304f335f8a41c037143e58f1541538b3ae
```

Docker images, ROCm, HIP and other third-party dependencies are not redistributed here and remain under their respective licenses.

## External optimization research

References to Maya, Ruby, upstream pull requests and external benchmark results are provided for research context. They are not claimed as measurements on this repository's 2×MI50 system. The Qwen4 DFlash2 capture in `patches/qwen4-dflash2-attn-mix.patch` is based on `ggml-org/llama.cpp` PR #33695 and remains MIT-licensed. DFlash2 weights are not redistributed; see https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2 and https://huggingface.co/ponzles/Qwen4-35B-A3B-DFlash2-FP4-GGUF.

The optional Russian Fix adapter at https://huggingface.co/0xHgageface/Qwen4-35B-A3B-Russian-Fix-LoRA is Apache-2.0 and is not redistributed here. Its model-card benchmarks are external evidence, not VEGA FORGE results.
