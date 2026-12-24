"""Draw PN-E3: why the array-size window moves (v0.2 frozen decomposition).

Reads results/window_decomposition.csv and results/window_mechanism_summary.json.
The figure is a schematic/derived chart, not a physical floorplan. It carries a
SYNTHETIC label because every number comes from scenario S1.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from PIL import Image, ImageDraw

from figures.make_pn_f1 import (
    ACT,
    BG,
    BLUE,
    BORDER,
    CONV,
    DARK,
    INK,
    MOVE,
    MUTED,
    NOISE,
    PANEL,
    font,
    round_rect,
    text,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
DATA = RESULTS / "window_decomposition.csv"
SUMMARY = RESULTS / "window_mechanism_summary.json"
OUTPUT = FIGURES / "PN-E3-v0.2-阵列规模窗口机制.png"

W, H = 2400, 1800
SHAPES = ["128x32", "256x64", "512x128"]
PLOT_BITS = [8, 9, 10, 11, 12, 13]
TERMS = [
    ("conv", "E_conv", CONV, "#F2ECF8"),
    ("move", "E_mov", MOVE, "#F8E4DA"),
    ("act", "E_act", ACT, "#E5F1ED"),
    ("oh", "E_oh", BLUE, "#E8F0F5"),
    ("setup_amortized", "E_setup/R", NOISE, "#F8EEDB"),
]


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def hex_to_rgb(color: str):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def fmt_ranges(bits: list[int]) -> str:
    if not bits:
        return "无"
    bits = sorted(bits)
    pieces = []
    start = previous = bits[0]
    for b in bits[1:]:
        if b == previous + 1:
            previous = b
        else:
            pieces.append(str(start) if start == previous else f"{start}–{previous}")
            start = previous = b
    pieces.append(str(start) if start == previous else f"{start}–{previous}")
    return "、".join(pieces)


def draw_legend(draw: ImageDraw.ImageDraw) -> None:
    x = 72
    y = 180
    for _, name, color, _ in TERMS:
        draw.rounded_rectangle((x, y + 4, x + 24, y + 28), radius=4, fill=color)
        text(draw, (x + 34, y), name, 22, INK)
        x += 34 + max(88, int(len(name) * 17))
        x += 25
    # wr is zero in every displayed run; show it explicitly with an empty swatch.
    draw.rounded_rectangle((x, y + 4, x + 24, y + 28), radius=4, fill=PANEL,
                           outline=DARK, width=2)
    text(draw, (x + 34, y), "E_wr = 0（静态推理）", 22, INK)
    text(draw, (1760, y), "条形按 E_analog_total 的份额归一化", 21, MUTED)


def draw_panel(draw: ImageDraw.ImageDraw, x: int, y: int, shape: str,
               rows: list[dict], boundary: dict) -> None:
    w, h = 740, 755
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)

    K, N = map(int, shape.split("x"))
    text(draw, (x + 34, y + 27), f"{K} × {N}", 46, INK, bold=True)
    badge_text = f"双门窗口 {fmt_ranges(boundary['both_gates_bits'])} bit"
    bw = 46 + len(badge_text) * 19
    round_rect(draw, (x + w - bw - 30, y + 34, x + w - 30, y + 86), radius=16,
               fill="#E3F2EE", outline=ACT, width=2)
    text(draw, (x + w - bw - 6, y + 42), badge_text, 22, ACT, bold=True)

    quality = boundary["quality_pass_bits"]
    netwin = boundary["net_win_bits"]
    subtitle = f"质量过门 {fmt_ranges(quality)} bit · χ_C<1 上界 {max(netwin)} bit"
    text(draw, (x + 36, y + 92), subtitle, 21, MUTED)

    gx1, gx2 = x + 92, x + w - 38
    gy1, gy2 = y + 210, y + 622
    plot_h = gy2 - gy1

    # grid + y labels
    for fraction in (0.0, 0.25, 0.50, 0.75, 1.0):
        yy = gy2 - fraction * plot_h
        draw.line([(gx1, yy), (gx2, yy)], fill="#E7E3D9", width=2)
        text(draw, (gx1 - 14, yy), f"{int(fraction * 100)}%", 20, MUTED, anchor="rm")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#96A1A8", width=3)

    step = (gx2 - gx1) / len(PLOT_BITS)
    bar_width = 64
    for i, bits in enumerate(PLOT_BITS):
        row = next(r for r in rows if r["shape"] == shape and int(r["dac_bits"]) == bits)
        cx = gx1 + (i + 0.5) * step
        bottom = gy2
        for key, _, color, _ in TERMS:
            share = float(row[f"share_analog_{key}"])
            top = bottom - share * plot_h
            if top < gy2 - plot_h:
                top = gy2 - plot_h
            if bottom - top > 0.0:
                draw.rectangle((cx - bar_width / 2, top, cx + bar_width / 2, bottom),
                               fill=color)
            # Label the big conversion and (where big enough) movement chunks.
            if key in ("conv", "move") and share > 0.075:
                center = (top + bottom) / 2
                text(draw, (cx, center), f"{share * 100:.1f}%", 19, "#FFFFFF",
                     bold=True, anchor="mm")
            bottom = top
        # Outline the full bar for crisp edges.
        draw.rectangle((cx - bar_width / 2, gy2 - plot_h, cx + bar_width / 2, gy2),
                       outline="#5E6870", width=2)
        # status
        both = row["both_gates"] == "True"
        quality_pass = row["quality_pass"] == "True"
        if both:
            status, status_color = "双门", ACT
        elif not quality_pass:
            status, status_color = "质量×", MOVE
        else:
            status, status_color = "χ≥1", CONV
        text(draw, (cx, gy1 - 54), status, 19, status_color, bold=True, anchor="ma")
        text(draw, (cx, gy2 + 17), str(bits), 22, INK, bold=both, anchor="ma")

    text(draw, ((gx1 + gx2) / 2, gy2 + 54), "DAC / ADC 位宽（bit）", 22, MUTED, anchor="ma")
    text(draw, (x + 34, y + 708),
         "E_wr = 0：static_inference，refresh_fraction_per_eval = 0。",
         18, MUTED)
    text(draw, (x + 34, y + 732),
         "E_setup/R 为首次编程摊销；E_act、E_oh 占比均 <1%。",
         18, MUTED)


def main() -> None:
    data = load_csv(DATA)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    boundaries = summary["boundaries_by_shape"]

    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 30), "PN-E3  /  v0.2 FROZEN  /  WINDOW-MOVEMENT MECHANISM  /  SYNTHETIC SCENARIO S1",
         22, BLUE, bold=True)
    text(draw, (68, 65), "窗口为什么右移：余量按 K·N 增长，转换账单只按 K+N 增长",
         52, INK, bold=True)
    text(draw, (72, 137),
         "v0.2 冻结扫描（非实测）：输入/权重 12 bit、输出 16 bit、B=1、R=1000、无噪声；所有数值仅属合成 S1。",
         24, MUTED)
    round_rect(draw, (1938, 38, 2330, 95), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1962, 49), "SYNTHETIC · 不是实测", 23, MOVE, bold=True)

    draw_legend(draw)

    y0 = 235
    for i, shape in enumerate(SHAPES):
        subset = [r for r in data if r["shape"] == shape]
        draw_panel(draw, 70 + i * 760, y0, shape, subset, boundaries[shape])

    # ---------------- mechanism panel -----------------------------------
    mx, my, mw, mh = 70, 1020, 2260, 702
    round_rect(draw, (mx, my, mx + mw, my + mh), radius=24, fill=PANEL, outline=BORDER, width=3)
    text(draw, (mx + 30, my + 17),
         "10-bit 的规模账：余量约 ×4，转换账单 ×2", 29, INK, bold=True)
    text(draw, (mx + 32, my + 58),
         "数据来自 v0.2 冻结网格；E_B、E_conv、B_C、χ_C 均为 pJ／无量纲的合成模型量。",
         21, MUTED)

    mechanism = {r["shape"]: r for r in summary["mechanism_at_10bit"]}

    # table
    cols = [100, 235, 470, 630, 820, 1060, 1160, 1310]
    heads = ["形状", "权重搬运 bits/次", "DAC+ADC 事件", "E_conv / pJ", "B_C / pJ",
             "χ_C", "双门窗口", "E_B / pJ"]
    for cx, head in zip(cols, heads):
        text(draw, (cx, my + 100), head, 20, MUTED, bold=True)
    for i, shape in enumerate(SHAPES):
        row = mechanism[shape]
        yy = my + 135 + i * 32
        window = f"{fmt_ranges(boundaries[shape]['both_gates_bits'])} bit"
        cells = [
            f"{row['K']}×{row['N']}",
            f"{row['weight_read_bits_per_eval']:,}",
            f"{row['conversion_events']}",
            f"{row['E_conv_analog_pj']:,.1f}",
            f"{row['conversion_headroom_pj']:,.1f}",
            f"{row['chi_C']:.3f}",
            window,
            f"{row['E_digital_total_pj']:,.1f}",
        ]
        for cx, cell in zip(cols, cells):
            text(draw, (cx, yy), cell, 21, INK if cx != cols[6] else ACT,
                 bold=(cx == cols[6]))
    draw.line([(100, my + 231), (1487, my + 231)], fill=BORDER, width=2)

    notes = [
        "① 规模 K、N 各 ×2：E_B 的主导权重搬运 ∝K·N → ×4；E_conv 的事件数 ∝K+N → ×2，所以 χ_C 约 ×1/2。",
        "② 位宽 b→b+1：S1 的 e_DAC、e_ADC 按 2^(b−8) → ×2；E_B 主项不随位数变，所以 χ_C 约 ×2，直到 ≥1。",
        "③ 质量门槛：三个形状都从 10 bit 起把相对 L2 压到 ≤1%；变化的不是左边界，而是由余量决定的收益右边界。",
        "④ E_wr=0：所有显示运行都是 static_inference、无刷新；E_oh=50 pJ/pass、E_act 与 E_setup/R 的占比都远小于 1%。",
    ]
    for i, note in enumerate(notes):
        text(draw, (100, my + 254 + i * 36), note, 21, INK)

    # mechanism dark box
    bx1, by1, bx2, by2 = 1530, 1050, 2298, 1688
    round_rect(draw, (bx1, by1, bx2, by2), radius=20, fill=DARK, outline=DARK, width=2)
    text(draw, (bx1 + 28, by1 + 22), "机制（只用 S1 的显式假设）", 28, "#A9DAD7", bold=True)
    formulas = [
        "E_B,dom ≈ κ_host · K·N·b_w",
        "E_conv ≈ K·e_DAC(b) + N·e_ADC(b)",
        "e_DAC, e_ADC ∝ 2^(b−8)   [S1]",
        "χ_C = E_conv / (E_B − E_C,¬conv)",
    ]
    for i, line in enumerate(formulas):
        text(draw, (bx1 + 30, by1 + 79 + i * 41), line, 25, "#F7F4EC")
    draw.line([(bx1 + 30, by1 + 252), (bx2 - 30, by1 + 252)], fill="#4B6373", width=2)
    bullets = [
        "规模：K、N 各 ×2",
        "  E_B 主项 ×4；E_conv ×2 → χ_C ×1/2",
        "",
        "位宽：b→b+1",
        "  E_conv ×2；E_B 基本不变 → χ_C ×2",
        "",
        "质量门槛（相对 L2 ≤1%）：",
        "  10 bit 起三形状均过；给窗口左边界。",
        "收益门槛（χ_C <1）：",
        "  E_B 余量给右边界；形状越大，",
        "  可负担的位数越多。",
    ]
    for i, line in enumerate(bullets):
        text(draw, (bx1 + 30, by1 + 278 + i * 31), line, 21,
             "#A9DAD7" if line.endswith("：") else "#F7F4EC",
             bold=line.endswith("："))

    text(draw, (72, 1742),
         "来源：results/window_decomposition.csv、window_mechanism_summary.json（读自 v0.2 冻结网格，不重跑仿真） · 所有数值仅属 S1 合成情景。",
         20, MUTED)
    text(draw, (2328, 1742), "PN-E3 · v0.2", 20, MUTED, anchor="ra")

    img.save(OUTPUT, optimize=True)
    print("wrote", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
