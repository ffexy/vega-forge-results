# Result data

Values come from the experiments documented in `docs/VEGA-FORGE-2026-12-06.md` and `docs/DFLASH2.md`. Empty cells mean that a value was not measured for that specific run. No missing values are inferred from other profiles.

## Files

- `qwen4-long-context.csv`: clean upstream Qwen4, F16 KV, `ub1024`, graphs OFF, internal AllReduce.
- `qwen4-microbatch.csv`: Qwen4 `ub256`, `ub1024`, and `ub2048` at depths 0 and 8192.
- `qwen4-kv-128k.csv`: F16 versus Q8_0 KV at depth 131072. Q8 has one repetition; its zero standard deviation is not a stability estimate.
- `qwen4-furnace-context.csv`: Furnace PLE, plain CLI, three samples at each depth through 131072.
- `qwen4-furnace-mtp-context.csv`: deterministic-text CLI with MTP1. The 128K row records the confirmed OOM rather than an inferred throughput.
- `inkling-ab.csv`: short-decode A/B experiments and the F16/Q8 comparison at depth 53248.
- `inkling-server-context.csv`: real server requests. VRAM values in the daily 64K rows are phase maxima, not independent per-request allocations.
- `qwen4-dflash2-context.csv`: DFlash2 PP512, PP8192, TG128, and acceptance through 128K with F16 KV.
- `qwen4-dflash2-kv-128k.csv`: controlled F16 versus Q8_0 comparison at 128K.
- `qwen4-dflash2-sweep.csv`: short K, device, quantization, and n-gram comparisons.
- `qwen4-dflash2-context.json`: depth matrix and earlier baseline references.
- `qwen4-dflash2-kv-comparison.json`: exact 128K KV comparison and VRAM.
- `ruby-mtp-context.csv`: Ruby v2.0 with the MTP head 1207 at depth 3 and gap 2, `G9_MULTI=1`, Russian Fix LoRA, F16 KV;
  PP512, PP8192, TG128, acceptance and card sensors by depth through 64K, with the 128K row recording the fit refusal.
- `ruby-modes.csv`: plain, MTP1, MTP3 with gap 2 and DFlash2 K=3 decode at depth 0 on the same prompt.
- `ruby-mtp-context.json`: the same depth matrix with the cold PP runs and the raw TG samples.
- `ruby-lora-ab.csv`: Russian Fix LoRA on versus off on the same Ruby v2.0 prompt; two TG samples each and the draft acceptance of the same runs. No decode cost; acceptance 64.0% to 65.5%.
- `hardware-manifest.json`: hardware, software, model hashes, engine commits, and methodology.

PP is prompt processing tokens/s. TG is token generation tokens/s. Depth is the pre-filled context length for `llama-bench`; `prompt_tokens` is the actual server request size. Different models, engines, KV types, microbatches, and test methods must not be treated as one controlled sample.

Run validation and regenerate the SVG figures with:

```bash
python3 scripts/validate_results.py
python3 scripts/generate_plots.py
python3 scripts/generate_plots.py --check
```
