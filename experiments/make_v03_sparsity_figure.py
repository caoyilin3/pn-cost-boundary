"""PN-E7: v0.3 sparse expanded sweep (S1, quantization-only).

Reads results/v0.3/sparsity_grid.csv and sparsity_summary.json.
"""

from __future__ import annotations

import csv
import json
import math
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
DATA = ROOT / "results" / "v0.3" / "sparsity_grid.csv"
OUTPUT = ROOT / "figures" / "PN-E7-v0.3-稀疏度形状量程.png"
W, H = 2400, 1500
SHAPES = ["128x32", "256x64", "512x128"]
SPARSITIES = [0.0, 0.25, 0.5, 0.75, 0.9]
MODES = [
    ("input_random_zero", "输入随机零", BLUE),
    ("weight_random_zero", "权重随机零", MOVE),
    ("weight_columns_zero", "权重整列零", ACT),
    ("weight_rows_zero", "权重整行零", CONV),
]
PASS = "#1D8A59"


def load():
    with DATA.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return rows


def by_key(rows):
    return {(r["shape"], r["mode"], float(r["sparsity"]),
             float(r["adc_range_scale"])): r for r in rows}


def draw_top_panel(draw, idx_map, shape, x, y):
    w, h = 740, 640
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    text(draw, (x + 30, y + 24), f"{shape.split('x')[0]} × {shape.split('x')[1]}", 37, INK, bold=True)
    text(draw, (x + 30, y + 72), "ADC 量程 = 0.5 × v0.2 基准 · DAC=ADC=10 bit · 无随机项", 20, MUTED)

    gx1, gx2 = x + 86, x + w - 42
    gy1, gy2 = y + 150, y + h - 92
    ymax = 0.016
    xvals = [0.0] + [s for s in SPARSITIES if s > 0]

    def sx(s):
        return gx1 + (s - 0.0) / 0.9 * (gx2 - gx1)

    def sy(v):
        return gy2 - min(v, ymax) / ymax * (gy2 - gy1)

    for pct in (0, 0.5, 1.0, 1.5):
        yy = sy(pct / 100.0)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E8E4DA", width=2)
        text(draw, (gx1 - 12, yy), f"{pct:.1f}%", 19, MUTED, anchor="rm")
    # target line
    yy = sy(0.01)
    for a in range(int(gx1), int(gx2), 20):
        draw.line([(a, yy), (min(a + 11, gx2), yy)], fill=NOISE, width=3)
    for s in xvals:
        xx = sx(s)
        draw.line([(xx, gy1), (xx, gy2)], fill="#EFEBE2", width=1)
        text(draw, (xx, gy2 + 18), "0" if s == 0 else f"{int(round(s*100))}%", 20, INK, anchor="ma")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#96A1A8", width=3)
    text(draw, ((gx1 + gx2) / 2, gy2 + 52), "零的比例（dense 为 0）", 20, MUTED, anchor="ma")

    dense_row = idx_map[(shape, "dense", 0.0, 0.5)]
    dense_err = float(dense_row["relative_l2_error"])
    draw.line([(gx1, sy(dense_err)), (gx2, sy(dense_err))], fill="#B8B4A9", width=2)
    text(draw, (gx1 + 6, sy(dense_err) + 4), "dense 基线", 17, MUTED)

    for mode, _, color in MODES:
        pts = [(sx(0.0), sy(dense_err))]
        for s in SPARSITIES[1:]:
            row = idx_map[(shape, mode, s, 0.5)]
            pts.append((sx(s), sy(float(row["relative_l2_error"]))))
        draw.line(pts, fill=color, width=4, joint="curve")
        for px, py in pts:
            draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)

def draw_range_panel(draw, idx_map):
    x, y, w, h = 70, 900, 1440, 505
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    text(draw, (x + 30, y + 22),
         "B｜256×64 · 权重随机零：ADC 量程能救回质量门", 29, INK, bold=True)
    text(draw, (x + 32, y + 64),
         "同一零掩码、只改 ADC 量程倍数；横轴对数 · 每个点=一次 GEMV",
         20, MUTED)
    # sparsity legend for the bottom panel
    lx = x + 900
    for s, color in [(0.25, "#E3A787"), (0.5, "#CC774D"), (0.75, "#AD5430"), (0.9, "#733B25")]:
        draw.line([(lx, y + 77), (lx + 28, y + 77)], fill=color, width=5)
        text(draw, (lx + 35, y + 65), f"{int(s*100)}%", 18, color, bold=True)
        lx += 118

    gx1, gx2 = x + 110, x + w - 45
    gy1, gy2 = y + 135, y + h - 90
    scales = [0.125, 0.25, 0.5, 1.0, 2.0]
    ylo, yhi = 0.0015, 0.07

    def sx(v):
        return gx1 + (math.log10(v) - math.log10(0.125)) / (math.log10(2.0) - math.log10(0.125)) * (gx2 - gx1)

    def sy(v):
        v = min(max(v, ylo), yhi)
        return gy2 - (math.log10(v) - math.log10(ylo)) / (math.log10(yhi) - math.log10(ylo)) * (gy2 - gy1)

    for sc in scales:
        xx = sx(sc)
        draw.line([(xx, gy1), (xx, gy2)], fill="#E8E4DA", width=2)
        label = {0.125: "0.125×", 0.25: "0.25×", 0.5: "0.5×", 1.0: "1×", 2.0: "2×"}[sc]
        text(draw, (xx, gy2 + 15), label, 20, INK, anchor="ma")
    for val, label in [(0.002, "0.2%"), (0.005, "0.5%"), (0.01, "1%"), (0.02, "2%"),
                       (0.05, "5%")]:
        yy = sy(val)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E8E4DA", width=2)
        text(draw, (gx1 - 12, yy), label, 19, MUTED, anchor="rm")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#96A1A8", width=3)
    # base range line
    xx = sx(1.0)
    for a in range(int(gy1), int(gy2), 16):
        draw.line([(xx, a), (xx, min(a + 8, gy2))], fill=NOISE, width=2)
    text(draw, (xx - 5, gy1 + 2), "1× = v0.2 base", 18, NOISE, anchor="ra")
    yy = sy(0.01)
    for a in range(int(gx1), int(gx2), 20):
        draw.line([(a, yy), (min(a + 11, gx2), yy)], fill=NOISE, width=3)
    text(draw, (gx1 + 8, yy - 27), "质量门槛 1%", 19, NOISE, bold=True)

    colors = {0.25: "#E3A787", 0.5: "#CC774D", 0.75: "#AD5430", 0.9: "#733B25"}
    for s, color in colors.items():
        pts = []
        for sc in scales:
            row = idx_map[("256x64", "weight_random_zero", s, sc)]
            pts.append((sx(sc), sy(float(row["relative_l2_error"]))))
        draw.line(pts, fill=color, width=4, joint="curve")
        for cx, cy in pts:
            draw.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=color)
    text(draw, (x + 32, y + h - 38),
         "整列零不在此面板（见上排 ACT 线）：256×64 整列零到 75% 仍≤1%（90% 为 1.11%），随机零从 50% 起就掉出；512×128 整列零到 90% 仍≤1%。",
         18, MUTED)


def draw_side_panel(draw):
    x, y, w, h = 1540, 900, 790, 505
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    text(draw, (x + 28, y + 22), "为什么会这样？", 31, INK, bold=True)
    lines = [
        "• 权重随机零：列几乎仍活跃。column_gating 不删列，",
        "  N_exec 与 ADC 事件不降；输出 RMS 约 ∝√(1−s)，",
        "  固定 ADC 量程下量化步长不变 → 相对误差 ↑。",
        "",
        "• 输入随机零：skip_zero_input_rows 只跳过全零输入行；",
        "  活跃列仍全部转换，信号尺度也随 √(1−s) 缩小。",
        "",
        "• 整列零：一部分列真的不转换，N_exec 与 ADC 事件",
        "  随之减少；存活列的输出尺度不变，相对误差可以",
        "  维持，质量门晚得多才挂。",
        "",
        "• 整行零：只门控列的实现不省 ADC 事件；它和随机零",
        "  一样主要压缩输出 RMS。",
        "",
        "• 量程自适应能救一部分（约 0.25×）；但这是以饱和",
        "  风险换精度，必须和量程一起报，不能当免费动态范围。",
    ]
    for i, line in enumerate(lines):
        text(draw, (x + 28, y + 70 + i * 27), line, 19, INK)


def main():
    rows = load()
    idx_map = by_key(rows)
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 28), "PN-E7  /  v0.3 SPARSITY × SHAPE × ADC RANGE  /  SYNTHETIC SCENARIO S1",
         22, BLUE, bold=True)
    text(draw, (68, 63), "随机零会先撞质量门：因为活跃列没少，信号尺度却小了",
         49, INK, bold=True)
    text(draw, (72, 133),
         "受控 GEMV · 无随机/非线性器件噪声 · 质量=相对 L2 ≤1% · DAC=ADC=10 bit · 三个形状、五档量程、四档稀疏",
         23, MUTED)
    round_rect(draw, (1942, 36, 2330, 94), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1964, 47), "SYNTHETIC · 非实测", 23, MOVE, bold=True)

    # legend
    lx, ly = 72, 184
    for mode, label, color in MODES:
        draw.line([(lx, ly + 14), (lx + 48, ly + 14)], fill=color, width=4)
        draw.ellipse((lx + 19, ly + 9, lx + 29, ly + 19), fill=color)
        text(draw, (lx + 58, ly), label, 21, MUTED)
        lx += 58 + len(label) * 25 + 40
    draw.line([(lx, ly + 14), (lx + 18, ly + 14)], fill=NOISE, width=3)
    draw.line([(lx + 28, ly + 14), (lx + 46, ly + 14)], fill=NOISE, width=3)
    text(draw, (lx + 58, ly), "金虚线 = 1% 质量门槛", 21, MUTED)

    y0 = 232
    for i, shape in enumerate(SHAPES):
        draw_top_panel(draw, idx_map, shape, 70 + i * 760, y0)

    draw_range_panel(draw, idx_map)
    draw_side_panel(draw)

    # footnote
    text(draw, (72, 1434),
         "来源：results/v0.3/sparsity_grid.csv / sparsity_summary.json（v0.3，255 行 = 3 形状 × 5 量程 × (dense + 4 模式×4 稀疏度)） · 所有能量/质量均为 S1 合成仿真，不是芯片实测。",
         19, MUTED)

    img.save(OUTPUT, optimize=True)
    print("wrote", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
