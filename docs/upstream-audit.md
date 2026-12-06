# Upstream and License Audit

**Audit date:** 2026-12-05, Europe/Moscow

The audit used public GitHub REST API metadata, commit endpoints, and decoded root `LICENSE` files. It did not inspect the local `slop-g906` history. Branch state is captured only at the listed commits.

| Repository | Default branch | Audited commit | Root license |
|---|---|---|---|
| [thejacer/slop.cpp](https://github.com/thejacer/slop.cpp) | `main` | [`fe738342866d4d9719ddeb0bc0c26229a380c7fa`](https://github.com/thejacer/slop.cpp/commit/fe738342866d4d9719ddeb0bc0c26229a380c7fa) | MIT |
| [G0ldd1/mi50-playground](https://github.com/G0ldd1/mi50-playground) | `main` | [`4dcb02f48b374eddba4efe3b86e37a8d1fedcd78`](https://github.com/G0ldd1/mi50-playground/commit/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78) | MIT |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | `master` | [`489b7443e8611f256bef3bdd0d3344ec4510060d`](https://github.com/ggml-org/llama.cpp/commit/489b7443e8611f256bef3bdd0d3344ec4510060d) | MIT |

## Verified Notices

`slop.cpp` and `llama.cpp` root licenses contain:

```text
MIT License
Copyright (c) 2023-2026 The ggml authors
```

`mi50-playground` contains:

```text
MIT License
Copyright (c) 2026 Peasant Smith and the Project Maya contributors
Copyright (c) 2026 Niko1221 and the Strata contributors
```

Pinned license links:

- [slop.cpp LICENSE](https://github.com/thejacer/slop.cpp/blob/fe738342866d4d9719ddeb0bc0c26229a380c7fa/LICENSE)
- [mi50-playground LICENSE](https://github.com/G0ldd1/mi50-playground/blob/4dcb02f48b374eddba4efe3b86e37a8d1fedcd78/LICENSE)
- [llama.cpp LICENSE](https://github.com/ggml-org/llama.cpp/blob/489b7443e8611f256bef3bdd0d3344ec4510060d/LICENSE)

## Scope and Limitations

- The audit covers repository metadata and root licenses, not every nested dependency or notice.
- The `llama.cpp` audited HEAD is not assigned as the local fork's base.
- Public APIs cannot establish local uncommitted changes, borrowed revisions, or actual ancestry.
- A missing license at one path would not prove its absence elsewhere; every requested root `LICENSE` in this audit returned HTTP 200.
- `slop-g906` later used for the experiments was separately frozen at `49f12e52dc64a4db56102f3df82a76d08e8582c3` with a byte-identical gfx906 patch to the corresponding `mi50-playground` file.

Before publishing a complete source fork, verify its clean clone, merge-base, tracked and untracked changes, borrowed revisions, complete notices, and clean build. Own VEGA FORGE materials use MIT with copyright `ffexy`; all third-party notices remain in force. See `NOTICE.md`.
