"""Draw PN-E1 (bit/quality/conversion boundary) and PN-E2 (sparsity).

Reads results/gemv_grid_sweep.csv and results/gemv_sparsity_sweep.csv.
Requires Pillow and a CJK font. All results remain labelled synthetic.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from PIL import Image, ImageDraw

from figures.make_pn_f1 import (
    ACT,
    BG,
    BLUE,
    BORDER,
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
GRID = RESULTS / "gemv_grid_sweep.csv"
SPARSITY = RESULTS / "gemv_sparsity_sweep.csv"

SHAPES = ["128x32", "256x64", "512x128"]
COLORS = {"128x32": "#2E6AC7", "256x64": "#D1682E", "512x128": "#148C82"}
BITS = [4, 6, 8, 9, 10, 11, 12, 13, 14]


def fmt_ranges(bits: list[int]) -> str:
    if not bits:
        return "无"
    bits = sorted(bits)
    out = []
    start = prev = bits[0]
    for b in bits[1:]:
        if b == prev + 1:
            prev = b
            continue
        out.append(str(start) if start == prev else f"{start}–{prev}")
        start = prev = b
    out.append(str(start) if start == prev else f"{start}–{prev}")
    return "、".join(out)


def hex_rgb(value: str):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def dashed_line(draw, p1, p2, fill, width=3, dash=12, gap=9):
    x1, y1 = p1
    x2, y2 = p2
    length = math.hypot(x2 - x1, y2 - y1)
    if not length:
        return
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    pos = 0.0
    while pos < length:
        end = min(pos + dash, length)
        draw.line([(x1 + ux * pos, y1 + uy * pos),
                   (x1 + ux * end, y1 + uy * end)], fill=fill, width=width)
        pos += dash + gap


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def draw_log_panel(draw, panel_box, rows, shapes, *, value_key, ylo, yhi, ticks,
                   threshold, title, y_label, threshold_label, panel_label,
                   value_is_percent=False):
    x, y, w, h = panel_box
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=2)
    text(draw, (x + 32, y + 22), title, 30, INK, bold=True)
    text(draw, (x + 34, y + 66), y_label, 21, MUTED)

    gx1, gx2 = x + 95, x + w - 55
    gy1, gy2 = y + 155, y + h - 112
    log_lo, log_hi = math.log10(ylo), math.log10(yhi)

    def sx(bits):
        return gx1 + (bits - 4) / 10.0 * (gx2 - gx1)

    def sy(val):
        val = max(min(val, yhi), ylo)
        return gy1 + (log_hi - math.log10(val)) / (log_hi - log_lo) * (gy2 - gy1)

    # grid + tick labels
    for tick, tick_label in ticks:
        yy = sy(tick)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E8E4DA", width=2)
        text(draw, (gx1 - 14, yy), tick_label, 20, MUTED, anchor="rm")
    for b in (4, 6, 8, 10, 12, 14):
        xx = sx(b)
        draw.line([(xx, gy1), (xx, gy2)], fill="#EEEBE3", width=2)
        text(draw, (xx, gy2 + 22), str(b), 22, INK, anchor="ma")
    text(draw, ((gx1 + gx2) / 2, gy2 + 63), "DAC / ADC 位宽（bit）", 22, MUTED, anchor="ma")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#99A4AB", width=3)

    # threshold
    yy = sy(threshold)
    dashed_line(draw, (gx1, yy), (gx2, yy), NOISE, width=3)
    label_x = gx2 - 8
    label = threshold_label
    text(draw, (label_x, yy - 9), label, 21, NOISE, bold=True, anchor="rs")

    highlight = []
    for shape in shapes:
        data = sorted([r for r in rows if r["shape"] == shape and r["sweep"] == "shape_bit"],
                      key=lambda r: int(r["dac_bits"]))
        pts = [(sx(int(r["dac_bits"])), sy(float(r[value_key]))) for r in data]
        color = hex_rgb(COLORS[shape])
        draw.line(pts, fill=color, width=5, joint="curve")
        for (px, py), r in zip(pts, data):
            both = r["both_gates"] == "True"
            if both:
                draw.ellipse((px - 10, py - 10, px + 10, py + 10), fill=PANEL, outline=color, width=3)
                highlight.append((px, py, color))
            draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)

    # legend
    lx = x + w - 375
    for i, shape in enumerate(shapes):
        yy = y + 96 + i * 34
        color = hex_rgb(COLORS[shape])
        draw.line([(lx, yy + 12), (lx + 46, yy + 12)], fill=color, width=5)
        draw.ellipse((lx + 20, yy + 8, lx + 28, yy + 16), fill=color)
        text(draw, (lx + 58, yy), shape.replace("x", " × "), 21, MUTED)
    # Ring note sits below the legend lines.
    ly = y + 96 + 3 * 34 + 8
    draw.ellipse((lx, ly + 4, lx + 20, ly + 24), fill=PANEL, outline=INK, width=2)
    draw.ellipse((lx + 7, ly + 11, lx + 13, ly + 17), fill=INK)
    text(draw, (lx + 30, ly), "双门通过", 21, MUTED)
    text(draw, (x + 30, y + h - 37), panel_label, 20, MUTED)


def figure_e1():
    rows = load_csv(GRID)
    W, H = 2200, 1310
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 33), "PN-E1  /  CONTROLLED GEMV  /  SYNTHETIC SCENARIO S1", 22, BLUE, bold=True)
    text(draw, (68, 68), "精度的门槛，与转换预算的门槛", 55, INK, bold=True)
    text(draw, (72, 145),
         "合成参数下的受控 GEMV（非实测）：输入/权重 12 bit、输出 16 bit、批 1、R=1000、无噪声",
         25, MUTED)
    # warning pill
    round_rect(draw, (1732, 50, 2128, 112), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1764, 64), "SYNTHETIC · 不是芯片实测", 24, MOVE, bold=True)

    a_box = (70, 215, 1005, 820)
    b_box = (1125, 215, 1005, 820)
    a_ticks = [(0.001, "0.1%"), (0.003, "0.3%"), (0.01, "1%"), (0.03, "3%"),
               (0.1, "10%"), (0.3, "30%"), (0.8, "80%")]
    b_ticks = [(0.003, "0.003"), (0.01, "0.01"), (0.1, "0.1"), (1.0, "1"), (10.0, "10")]

    draw_log_panel(draw, a_box, rows, SHAPES, value_key="analog_relative_l2_error",
                   ylo=0.0005, yhi=1.0, ticks=a_ticks, threshold=0.01,
                   title="A｜相对 L2 误差：低于 1% 才算质量过门",
                   y_label="相对 L2 误差（对数轴，越低越好）",
                   threshold_label="1% 质量门槛", panel_label="质量过门：误差 ≤ 1%")
    draw_log_panel(draw, b_box, rows, SHAPES, value_key="chi_C",
                   ylo=0.001, yhi=20.0, ticks=b_ticks, threshold=1.0,
                   title="B｜转换预算 χ_C：小于 1 才有净收益",
                   y_label="χ_C = E_conv / [E_B − (E_C − E_conv)]（对数轴）",
                   threshold_label="χ_C = 1", panel_label="收益过门：χ_C < 1")

    # bottom table
    ty = 1072
    round_rect(draw, (70, ty, 2130, ty + 167), radius=22, fill=PANEL, outline=BORDER, width=2)
    text(draw, (100, ty + 15), "读数：双门通过 = 相对 L2 ≤ 1% 且 χ_C < 1（仅在这个合成模型内）", 25, INK, bold=True)
    columns = [100, 330, 560, 840, 1210]
    heads = ["形状 K×N", "质量过门位宽", "χ_C < 1 位宽", "双门通过位宽", "解释"]
    for cx, head in zip(columns, heads):
        text(draw, (cx, ty + 60), head, 21, MUTED, bold=True)
    for i, shape in enumerate(SHAPES):
        data = [r for r in rows if r["shape"] == shape]
        q = [int(r["dac_bits"]) for r in data if r["quality_pass"] == "True"]
        n = [int(r["dac_bits"]) for r in data if r["net_win"] == "True"]
        both = [int(r["dac_bits"]) for r in data if r["both_gates"] == "True"]
        yy = ty + 94 + i * 23
        text(draw, (100, yy), shape.replace("x", " × "), 21, INK)
        text(draw, (330, yy), fmt_ranges(q), 21, INK)
        text(draw, (560, yy), fmt_ranges(n), 21, INK)
        text(draw, (840, yy), fmt_ranges(both), 21, ACT if both else MOVE, bold=bool(both))
        note = "可行窗口非空" if both else "无同时满足点"
        text(draw, (1210, yy), note, 21, MUTED)

    text(draw, (72, 1264),
         "来源：results/gemv_grid_sweep.csv · 仅改变 DAC/ADC 位宽并同步扫描形状；其余设置见 experiments/scenario.py · 不可外推为真实工艺阈值",
         20, MUTED)
    path = ROOT / "figures" / "PN-E1-精度与转换预算边界.png"
    img.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT))


def _bar(draw, x, y, w, h, fill, outline, radius=8):
    draw.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=fill, outline=outline, width=2)


def figure_e2():
    rows = load_csv(SPARSITY)
    selected = [r for r in rows if r["array_mode"] == "sparse_aware"
                and r["baseline_storage"] == "csr_weight_storage"]
    order = ["dense", "input_random_zero_50", "weight_random_zero_50",
             "weight_columns_zero_50"]
    by_variant = {r["variant"]: r for r in selected}
    labels = {
        "dense": "稠密",
        "input_random_zero_50": "输入随机 50% 零",
        "weight_random_zero_50": "权重随机 50% 零",
        "weight_columns_zero_50": "权重整列 50% 零",
    }
    dense_exec = float(by_variant["dense"]["analog_n_exec"])

    W, H = 2200, 1220
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)
    text(draw, (72, 33), "PN-E2  /  SPARSITY × ARRAY UTILISATION  /  SYNTHETIC SCENARIO S1", 22, BLUE, bold=True)
    text(draw, (68, 68), "同样是“50% 稀疏”，被跳过的阵列工作并不一样", 53, INK, bold=True)
    text(draw, (72, 142),
         "sparse-aware 模拟阵列对 CSR 权重压缩的数字基线 · 256×64 · 10-bit 转换 · 合成参数，非实测",
         25, MUTED)
    round_rect(draw, (1732, 50, 2128, 112), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1764, 64), "SYNTHETIC · 不是芯片实测", 24, MOVE, bold=True)

    # layout
    boxes = [(70, 215, 1005, 725), (1125, 215, 1005, 725)]
    for x, y, w, h in boxes:
        round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=2)

    # Panel A: n_exec relative to dense
    x, y, w, h = boxes[0]
    text(draw, (x + 32, y + 22), "A｜阵列实际激活的 MAC 槽位 N_exec", 30, INK, bold=True)
    text(draw, (x + 34, y + 68), "相对稠密配置的比例；越低表示被跳过的阵列工作越多", 21, MUTED)
    gx1, gx2 = x + 100, x + w - 60
    gy1, gy2 = y + 160, y + h - 155
    ymax = 1.2

    def ay(v):
        return gy2 - v / ymax * (gy2 - gy1)

    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        yy = ay(tick)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E8E4DA", width=2)
        text(draw, (gx1 - 15, yy), f"{int(tick*100)}%", 21, MUTED, anchor="rm")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#99A4AB", width=3)
    bar_w = 108
    centers = [gx1 + 120 + i * (gx2 - gx1 - 170) / 3 for i in range(4)]
    for cx, variant in zip(centers, order):
        value = float(by_variant[variant]["analog_n_exec"]) / dense_exec
        top = ay(value)
        _bar(draw, cx - bar_w / 2, top, bar_w, gy2 - top, "#7BA9B2", "#2E6A75")
        text(draw, (cx, top - 12), f"{value:.2f}", 22, INK, bold=True, anchor="md")
        text(draw, (cx, gy2 + 19), labels[variant], 22, INK, anchor="ma")
    text(draw, (x + 34, y + h - 49),
         "N_exec = 被驱动行×转换列；本扫描稠密=16320（1 行量化成零），比例按它归一。", 19, MUTED)

    # Panel B: chi_C under CSR baseline
    x, y, w, h = boxes[1]
    text(draw, (x + 32, y + 22), "B｜CSR 压缩基线下的转换预算 χ_C", 30, INK, bold=True)
    text(draw, (x + 34, y + 68), "低于 1 才净胜；色块同时标出 1% 相对误差质量是否过门", 21, MUTED)
    gx1, gx2 = x + 100, x + w - 60
    gy1, gy2 = y + 160, y + h - 155
    ymax = 1.1

    def by(v):
        return gy2 - v / ymax * (gy2 - gy1)

    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        yy = by(tick)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E8E4DA", width=2)
        text(draw, (gx1 - 15, yy), f"{tick:.2f}", 21, MUTED, anchor="rm")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#99A4AB", width=3)
    dashed_line(draw, (gx1, by(1.0)), (gx2, by(1.0)), NOISE, width=3)
    text(draw, (gx2 - 8, by(1.0) - 9), "χ_C = 1", 21, NOISE, bold=True, anchor="rs")
    centers = [gx1 + 120 + i * (gx2 - gx1 - 170) / 3 for i in range(4)]
    for cx, variant in zip(centers, order):
        value = float(by_variant[variant]["chi_C"])
        quality = by_variant[variant]["quality_pass"] == "True"
        fill, outline = (("#B7DCD4", "#1D7E74") if quality else ("#F4C6AE", "#B95532"))
        top = by(value)
        _bar(draw, cx - bar_w / 2, top, bar_w, gy2 - top, fill, outline)
        text(draw, (cx, top - 12), f"{value:.3f}", 22, INK, bold=True, anchor="md")
        text(draw, (cx, gy2 + 19), labels[variant], 22, INK, anchor="ma")
        status = "误差过门" if quality else "误差未过 1%"
        text(draw, (cx, gy2 + 50), status, 20, outline, bold=not quality, anchor="ma")

    # legend + bottom interpretation
    round_rect(draw, (70, 970, 2130, 1148), radius=22, fill=PANEL, outline=BORDER, width=2)
    text(draw, (100, 986), "这张图在说什么（全部只对当前合成模型成立）", 26, INK, bold=True)
    notes = [
        "• 权重随机 50% 零：每列几乎仍有非零权重，column-gating 省不了转换；N_exec 仍是稠密的 16320/16320，χ_C 反而因 CSR 基线更省权重搬运而升到 0.413。",
        "• 权重整列 50% 零：32 列被门控跳过，N_exec 降到 8160/16320；同时固定 ADC 量程下误差仍过 1%，χ_C 降到 0.239。结构比非零个数更关键。",
        "• 输入随机 50% 零：N_exec 可降到 8064，但固定量程下的相对 L2 误差升到 1.25%，质量门失败；稀疏节省与精度约束必须一起报，不能用同一句“更稀疏更省”。",
    ]
    for i, note in enumerate(notes):
        text(draw, (100, 1033 + i * 31), note, 21, INK)

    text(draw, (72, 1177),
         "来源：results/gemv_sparsity_sweep.csv（array_mode=sparse_aware, baseline_storage=csr_weight_storage） · 10-bit 转换 · S1 合成参数",
         20, MUTED)
    path = ROOT / "figures" / "PN-E2-稀疏性与阵列利用率.png"
    img.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT))


def main():
    figure_e1()
    figure_e2()


if __name__ == "__main__":
    main()
