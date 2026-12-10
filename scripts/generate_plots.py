#!/usr/bin/env python3
import argparse
import csv
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets"
W = 1000
COLORS = ["#2563eb", "#059669", "#dc2626", "#7c3aed"]


def rows(name):
    with (ROOT / "results" / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def depth(value):
    n = int(value)
    if n == 0:
        return "0"
    return f"{n / 1024:g}K"


def esc(value):
    return html.escape(str(value), quote=True)


def panel(labels, series, x, y, width, height, title, value_suffix=""):
    top = max(value for _, points in series for value in points) * 1.18
    top = max(top, 1.0)
    left = x + 72
    bottom = y + height
    plot_w = width - 180
    parts = [f'<text x="{x}" y="{y - 18}" class="panel-title">{esc(title)}</text>']
    for i in range(5):
        value = top * i / 4
        gy = bottom - height * i / 4
        parts.append(f'<line x1="{left}" y1="{gy:.2f}" x2="{x + width}" y2="{gy:.2f}" class="grid"/>')
        parts.append(f'<text x="{left - 10}" y="{gy + 4:.2f}" class="tick" text-anchor="end">{value:.0f}</text>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{x + width}" y2="{bottom}" class="axis"/>')
    for i, label in enumerate(labels):
        px = left + (plot_w * i / max(1, len(labels) - 1))
        parts.append(f'<text x="{px:.2f}" y="{bottom + 25}" class="tick" text-anchor="middle">{esc(label)}</text>')
    for index, (name, points) in enumerate(series):
        color = COLORS[index % len(COLORS)]
        coords = []
        for i, value in enumerate(points):
            px = left + plot_w * i / max(1, len(labels) - 1)
            py = bottom - height * value / top
            coords.append((px, py))
        path = " ".join(f"{px:.2f},{py:.2f}" for px, py in coords)
        parts.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="3"/>')
        for i, (px, py) in enumerate(coords):
            label_dy = -10 if index % 2 == 0 else 18
            label_dx = 0
            if i == 0 and len(series) > 1:
                label_dx = -24 if index % 2 == 0 else 24
            parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="4" fill="{color}"/>')
            parts.append(f'<text x="{px + label_dx:.2f}" y="{py + label_dy:.2f}" class="value" text-anchor="middle" fill="{color}">{points[i]:.2f}{esc(value_suffix)}</text>')
        legend_x = left + index * 180
        parts.append(f'<line x1="{legend_x}" y1="{y - 45}" x2="{legend_x + 24}" y2="{y - 45}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x + 32}" y="{y - 40}" class="legend">{esc(name)}</text>')
    return "\n".join(parts)


def svg_document(title, subtitle, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="650" viewBox="0 0 {W} 650" role="img" aria-labelledby="title desc">
<title id="title">{esc(title)}</title>
<desc id="desc">{esc(subtitle)}</desc>
<style>
text {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: #172033; }}
.title {{ font-size: 25px; font-weight: 700; }}
.subtitle {{ font-size: 14px; fill: #536176; }}
.panel-title {{ font-size: 17px; font-weight: 600; }}
.tick {{ font-size: 12px; fill: #64748b; }}
.value {{ font-size: 11px; font-weight: 600; }}
.legend {{ font-size: 13px; }}
.grid {{ stroke: #dbe2ec; stroke-width: 1; }}
.axis {{ stroke: #7d8a9c; stroke-width: 1.5; }}
</style>
<rect width="1000" height="650" fill="#ffffff"/>
<text x="40" y="42" class="title">{esc(title)}</text>
<text x="40" y="67" class="subtitle">{esc(subtitle)}</text>
{body}
</svg>
'''


def line_figure(title, subtitle, labels, pp_series, tg_series, pp_title="Prompt processing"):
    top = panel(labels, pp_series, 30, 135, 900, 175, pp_title, " tok/s")
    bottom = panel(labels, tg_series, 30, 435, 900, 155, "Token generation", " tok/s")
    return svg_document(title, subtitle, top + "\n" + bottom)


def memory_figure(data):
    labels = [depth(r["depth_tokens"]) for r in data]
    card0 = [float(r["vram_card0_mib"]) for r in data]
    card1 = [float(r["vram_card1_mib"]) for r in data]
    temp0 = [float(r["junction_card0_c"]) for r in data]
    temp1 = [float(r["junction_card1_c"]) for r in data]
    top = panel(labels, [("Card 0 VRAM (MiB)", card0), ("Card 1 VRAM (MiB)", card1)], 30, 135, 900, 175, "Peak VRAM")
    bottom = panel(labels, [("Card 0 junction (°C)", temp0), ("Card 1 junction (°C)", temp1)], 30, 435, 900, 155, "Peak junction temperature")
    return svg_document("Qwen4 memory and temperature", "F16 KV, ubatch 1024; 32K/64K share the same measured allocation peak", top + "\n" + bottom)


def bar_panel(title, labels, values, x, y, width, height):
    top = max(values) * 1.18
    parts = [f'<text x="{x}" y="{y - 18}" class="panel-title">{esc(title)}</text>']
    base = y + height
    for i in range(5):
        gy = base - height * i / 4
        parts.append(f'<line x1="{x + 70}" y1="{gy:.2f}" x2="{x + width}" y2="{gy:.2f}" class="grid"/>')
        parts.append(f'<text x="{x + 60}" y="{gy + 4:.2f}" class="tick" text-anchor="end">{top * i / 4:.0f}</text>')
    for i, (label, value) in enumerate(zip(labels, values)):
        bx = x + 150 + i * 350
        bh = height * value / top
        color = COLORS[i]
        parts.append(f'<rect x="{bx}" y="{base - bh:.2f}" width="150" height="{bh:.2f}" rx="5" fill="{color}"/>')
        parts.append(f'<text x="{bx + 75}" y="{base - bh - 12:.2f}" class="value" text-anchor="middle">{value:.2f}</text>')
        parts.append(f'<text x="{bx + 75}" y="{base + 25}" class="legend" text-anchor="middle">{esc(label)}</text>')
    return "\n".join(parts)


def generate():
    qwen = rows("qwen4-long-context.csv")
    labels = [depth(r["depth_tokens"]) for r in qwen]
    figures = {
        "qwen4-context.svg": line_figure(
            "Qwen4 on 2 × MI50",
            "Clean llama.cpp 15dd330, Q4_K_M, F16 KV, ubatch 1024, graphs OFF, internal AllReduce",
            labels,
            [("PP", [float(r["pp_mean"]) for r in qwen])],
            [("TG", [float(r["tg_mean"]) for r in qwen])],
        ),
        "qwen4-memory.svg": memory_figure([r for r in qwen if r["vram_card0_mib"]]),
    }
    inkling = [r for r in rows("inkling-server-context.csv") if r["status"] == "completed"]
    labels = ["43" if int(r["prompt_tokens"]) == 43 else f"{int(r['prompt_tokens']) / 1000:.1f}K" for r in inkling]
    figures["inkling-server-context.svg"] = line_figure(
        "Inkling server measurements by profile",
        "43–60.5K: daily 64K, ub512; 92.6K: long 128K allocation, ub256; F16 KV, 128 generated tokens",
        labels,
        [("PP", [float(r["pp_mean"]) for r in inkling])],
        [("TG", [float(r["tg_mean"]) for r in inkling])],
        "Prompt processing (43-token point is warm mean)",
    )
    kv = rows("qwen4-kv-128k.csv")
    labels = [r["kv"].upper() for r in kv]
    top = bar_panel("Prompt processing at 128K", labels, [float(r["pp_mean"]) for r in kv], 30, 135, 900, 175)
    bottom = bar_panel("Token generation at 128K", labels, [float(r["tg_mean"]) for r in kv], 30, 435, 900, 155)
    figures["qwen4-kv-128k.svg"] = svg_document(
        "Qwen4 F16 versus Q8 KV at 128K",
        "PP +28.7%, TG −33.9%; Q8 used one repetition",
        top + "\n" + bottom,
    )

    furnace = rows("qwen4-furnace-context.csv")
    figures["qwen4-furnace-context.svg"] = line_figure(
        "Qwen4 Furnace on 2 × MI50",
        "PLE pipeline, plain CLI, ub1024, F16 KV; mean of 3 samples per depth",
        [depth(r["depth_tokens"]) for r in furnace],
        [("PP512", [float(r["pp512_mean"]) for r in furnace]), ("PP8192", [float(r["pp8192_mean"]) for r in furnace])],
        [("TG128", [float(r["tg_mean"]) for r in furnace])],
    )

    mtp = [r for r in rows("qwen4-furnace-mtp-context.csv") if r["status"] == "pass"]
    figures["qwen4-furnace-mtp-context.svg"] = line_figure(
        "Qwen4 Furnace with MTP1",
        "Deterministic text, 128 output tokens; 96K passes, full 128K prompt reaches OOM",
        [depth(r["depth_tokens"]) for r in mtp],
        [("MTP1 PP", [float(r["pp_mean"]) for r in mtp])],
        [("MTP1 TG", [float(r["tg_mean"]) for r in mtp])],
    )

    common_depths = {"0", "8192", "16384", "32768", "65536"}
    plain_tg = {r["depth_tokens"]: float(r["tg_mean"]) for r in furnace if r["depth_tokens"] in common_depths}
    mtp_tg = {r["depth_tokens"]: float(r["tg_mean"]) for r in mtp if r["depth_tokens"] in common_depths}
    common = [r for r in mtp if r["depth_tokens"] in common_depths]
    figures["qwen4-furnace-tg-comparison.svg"] = line_figure(
        "Plain versus MTP1 decode",
        "Common deterministic-text depths; mean TG, 128 output tokens",
        [depth(r["depth_tokens"]) for r in common],
        [("MTP1 PP", [float(r["pp_mean"]) for r in common])],
        [("Plain TG", [plain_tg[r["depth_tokens"]] for r in common]), ("MTP1 TG", [mtp_tg[r["depth_tokens"]] for r in common])],
    )
    dflash = rows("qwen4-dflash2-context.csv")
    figures["qwen4-dflash2-context.svg"] = line_figure(
        "Qwen4 DFlash2 on 2 x MI50",
        "Q8_0 draft, K=3, ROCm1, F16 KV; one run per shape, cache_n=0",
        [depth(r["depth_tokens"]) for r in dflash],
        [("PP512", [float(r["pp512_mean"]) for r in dflash]), ("PP8192", [float(r["pp8192_mean"]) for r in dflash])],
        [("TG128", [float(r["tg_mean"]) for r in dflash])],
    )

    kv = rows("qwen4-dflash2-kv-128k.csv")
    labels = [r["kv"].upper() for r in kv]
    top = bar_panel("PP8192 at 128K", labels, [float(r["pp8192_mean"]) for r in kv], 30, 135, 900, 175)
    bottom = bar_panel("TG128 at 128K", labels, [float(r["tg_mean"]) for r in kv], 30, 435, 900, 155)
    figures["qwen4-dflash2-kv-128k.svg"] = svg_document(
        "Qwen4 DFlash2 F16 versus Q8 KV at 128K",
        "Same target, Q8_0 draft, prompts and K=3; F16 is faster on every metric",
        top + "\n" + bottom,
    )

    ruby = [r for r in rows("ruby-mtp-context.csv") if r["status"] == "pass"]
    figures["ruby-mtp-context.svg"] = line_figure(
        "Ruby v2.0 with MTP3 on 2 x MI50",
        "MTP head 1207, depth 3, gap 2, G9_MULTI=1, Russian-fix LoRA, F16 KV; TG mean of 3 samples, PP warm runs",
        [depth(r["depth_tokens"]) for r in ruby],
        [("PP512", [float(r["pp512_mean"]) for r in ruby]), ("PP8192", [float(r["pp8192_mean"]) for r in ruby])],
        [("TG128", [float(r["tg_mean"]) for r in ruby])],
    )

    modes = rows("ruby-modes.csv")
    mode_labels = [r["mode"] for r in modes]
    mode_top = panel(mode_labels, [("TG128", [float(r["tg_mean"]) for r in modes])], 30, 135, 900, 175, "Token generation", " tok/s")
    mode_bottom = panel(mode_labels, [("Tokens per cycle", [float(r["mean_acceptance_length"]) for r in modes])], 30, 435, 900, 155, "Tokens per cycle", "")
    figures["ruby-modes.svg"] = svg_document(
        "Ruby v2.0 decode modes at depth 0",
        "Same target, prompt and 128 output tokens; plain, MTP1, MTP3 with gap 2, DFlash2 K=3",
        mode_top + "\n" + mode_bottom,
    )

    sweep = [r for r in rows("qwen4-dflash2-sweep.csv") if r["config"].startswith("K")]
    figures["qwen4-dflash2-sweep.svg"] = line_figure(
        "DFlash2 block-size sweep on ROCm1",
        "Q8_0 draft, short code, prose and repetitive-code prompts",
        [r["config"].split("_")[0] for r in sweep],
        [("Repetitive code", [float(r["repeat_tg"]) for r in sweep])],
        [("Code", [float(r["code_tg"]) for r in sweep]), ("Prose", [float(r["prose_tg"]) for r in sweep])],
        "Repetitive-code token generation",
    )
    return figures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    figures = generate()
    if args.check:
        different = [name for name, content in figures.items() if not (OUT / name).exists() or (OUT / name).read_text(encoding="utf-8") != content]
        if different:
            raise SystemExit("SVG files are missing or stale: " + ", ".join(sorted(different)))
        print(f"SVG check passed: {len(figures)} figures are up to date")
        return
    OUT.mkdir(exist_ok=True)
    for name, content in figures.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print(OUT / name)


if __name__ == "__main__":
    main()
