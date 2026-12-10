#!/usr/bin/env python3
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_ROWS = {
    "qwen4-long-context.csv": 5,
    "qwen4-microbatch.csv": 6,
    "qwen4-kv-128k.csv": 2,
    "qwen4-furnace-context.csv": 6,
    "qwen4-furnace-mtp-context.csv": 7,
    "inkling-ab.csv": 21,
    "inkling-server-context.csv": 6,
    "qwen4-dflash2-context.csv": 6,
    "qwen4-dflash2-kv-128k.csv": 2,
    "qwen4-dflash2-sweep.csv": 8,
    "ruby-mtp-context.csv": 6,
    "ruby-modes.csv": 4,
}
NUMERIC_FIELDS = {
    "depth_tokens", "ubatch", "pp_mean", "pp_std", "tg_mean", "tg_std",
    "pp512_mean", "pp8192_mean", "vram_card0_mib", "vram_card1_mib",
    "junction_card0_c", "junction_card1_c", "prompt_tokens",
    "peak_vram_card0_mib", "peak_vram_card1_mib",
    "acceptance", "mean_acceptance_length", "vram_card0_bytes", "vram_card1_bytes",
    "tg_std", "drafts_per_cycle", "edge_card0_c", "edge_card1_c", "power_card0_w", "power_card1_w",
}


def load(name):
    path = ROOT / "results" / name
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames and len(reader.fieldnames) == len(set(reader.fieldnames)), name
        data = list(reader)
    assert len(data) == EXPECTED_ROWS[name], (name, len(data))
    for line, row in enumerate(data, 2):
        assert all(value is not None for value in row.values()), (name, line)
        for field in NUMERIC_FIELDS.intersection(row):
            value = row[field]
            if value:
                number = float(value)
                assert math.isfinite(number) and number >= 0, (name, line, field, value)
        if "repetitions" in row:
            reps = row["repetitions"]
            if reps != "2x5" and int(reps) == 0:
                assert row.get("status") == "thermal_abort" and not row.get("pp_mean") and not row.get("tg_mean"), (name, line, reps)
            else:
                assert reps == "2x5" or int(reps) > 0, (name, line, reps)
    return data


def main():
    data = {name: load(name) for name in EXPECTED_ROWS}
    long = data["qwen4-long-context.csv"]
    micro = data["qwen4-microbatch.csv"]
    kv = data["qwen4-kv-128k.csv"]
    for row in long:
        if int(row["ubatch"]) == 1024 and int(row["depth_tokens"]) in (0, 8192):
            match = [r for r in micro if r["ubatch"] == "1024" and r["depth_tokens"] == row["depth_tokens"]]
            assert len(match) == 1
            for field in ("pp_mean", "pp_std", "tg_mean", "tg_std"):
                assert row[field] == match[0][field], (field, row["depth_tokens"])
    for field in ("pp_mean", "pp_std", "tg_mean", "tg_std", "vram_card0_mib", "vram_card1_mib"):
        assert long[-1][field] == kv[0][field], field
    assert kv[1]["repetitions"] == "1"
    assert float(kv[1]["pp_mean"]) > float(kv[0]["pp_mean"])
    assert float(kv[1]["tg_mean"]) < float(kv[0]["tg_mean"])
    for row in data["qwen4-furnace-mtp-context.csv"]:
        if row["status"] == "oom":
            assert row["depth_tokens"] == "131072"
            assert not row["pp_mean"] and not row["tg_mean"]
        else:
            assert float(row["pp_mean"]) > 0 and float(row["tg_mean"]) > 0
    assert data["qwen4-furnace-context.csv"][-1]["status"] == "pass"

    for name in ("qwen4-dflash2-context.csv", "qwen4-dflash2-kv-128k.csv"):
        for row in data[name]:
            assert row["status"] == "pass"
            assert float(row["pp512_mean"]) > 0 and float(row["pp8192_mean"]) > 0 and float(row["tg_mean"]) > 0
            assert 0 <= float(row["acceptance"]) <= 1
            assert float(row["mean_acceptance_length"]) > 0
    kv = data["qwen4-dflash2-kv-128k.csv"]
    for field in ("pp512_mean", "pp8192_mean", "tg_mean"):
        assert float(kv[1][field]) > float(kv[0][field]), field
    assert int(kv[0]["vram_card0_bytes"]) > 0 and int(kv[1]["vram_card1_bytes"]) > 0
    assert data["qwen4-dflash2-sweep.csv"][0]["greedy_status"] == "pass"

    ruby = data["ruby-mtp-context.csv"]
    for row in ruby:
        if row["status"] == "does_not_fit":
            assert row["depth_tokens"] == "131072", row["depth_tokens"]
            assert not row["pp512_mean"] and not row["tg_mean"]
        else:
            assert row["status"] == "pass"
            assert float(row["pp512_mean"]) > 0 and float(row["pp8192_mean"]) > 0 and float(row["tg_mean"]) > 0
            assert 0 <= float(row["acceptance"]) <= 1
            assert float(row["mean_acceptance_length"]) > 0
    modes = data["ruby-modes.csv"]
    assert [r["mode"] for r in modes] == ["plain", "mtp1", "mtp3_gap2", "dflash2_k3"]
    for row in modes:
        assert row["status"] == "pass"
        assert float(row["tg_mean"]) > 0 and float(row["mean_acceptance_length"]) > 0
    assert float(modes[2]["tg_mean"]) > float(modes[0]["tg_mean"])

    manifest = json.loads((ROOT / "results" / "hardware-manifest.json").read_text(encoding="utf-8"))
    assert manifest["hardware"]["gpus"] == 2
    assert manifest["hardware"]["vram_mib_per_gpu"] == 16368
    assert manifest["engines"]["inkling"]["head"] == "49f12e52dc64a4db56102f3df82a76d08e8582c3"
    assert manifest["engines"]["qwen4"]["head"] == "15dd330d5529f7fbb158f2b0a9e93cec5fbcf548"
    assert manifest["engines"]["furnace_dflash2"]["head"] == "9e48825174260fe90190fbfeb80db46e024bcfe9"
    assert manifest["engines"]["furnace_dflash2"]["draft_sha256"] == "69afd6e2e61e7efa6010f55a8ada5892e9d46b8f8d9e9b72554b127501dfbbe9"
    assert manifest["models"]["inkling"]["size_bytes"] == 17478094496
    assert manifest["models"]["qwen4"]["size_bytes"] == 36007915232
    for model in manifest["models"].values():
        assert len(model["sha256"]) == 64 and int(model["sha256"], 16) >= 0
    print(f"Result validation passed: {sum(EXPECTED_ROWS.values())} CSV rows and hardware manifest")


if __name__ == "__main__":
    main()
