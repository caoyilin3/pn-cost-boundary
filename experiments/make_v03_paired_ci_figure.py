"""PN-E5: v0.3 paired multi-seed / multi-array-instance MNIST CIs.

Reads results/v0.3/paired_ci_summary.json, paired_ci_replicates.csv and
paired_ci_contrasts.json. Accuracy is on the real MNIST test split; the
non-idealities are simulated (D2D fixed per replicate). No energy is plotted.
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
BASE = ROOT / "results" / "v0.3"
SUMMARY = BASE / "paired_ci_summary.json"
REPLICATES = BASE / "paired_ci_replicates.csv"
CONTRASTS = BASE / "paired_ci_contrasts.json"
OUTPUT = ROOT / "figures" / "PN-E5-v0.3-多种子配对重复.png"

W, H = 2400, 1430
ORDER = [
    "d2d_c2c", "read_nl_drift", "all",
    "d2d_only", "c2c_only", "read_noise_only", "iv_nonlinearity_only", "drift_only",
]
LABELS = {
    "d2d_c2c": "D2D + C2C",
    "read_nl_drift": "读出噪声＋非线性＋漂移",
    "all": "全部同开",
    "d2d_only": "仅 D2D",
    "c2c_only": "仅 C2C",
    "read_noise_only": "仅读出噪声",
    "iv_nonlinearity_only": "仅 I–V 非线性",
    "drift_only": "仅漂移",
}
COLORS = {
    "d2d_c2c": BLUE,
    "read_nl_drift": MOVE,
    "all": ACT,
    "d2d_only": "#7388A5",
    "c2c_only": "#7388A5",
    "read_noise_only": "#D18B68",
    "iv_nonlinearity_only": "#9376AD",
    "drift_only": "#B79A55",
}
PANELS = [
    ("delta_Q_pp", "ΔQ｜百分点", "正=掉点，0=持平", -0.075, 0.42,
     [-0.05, 0.0, 0.10, 0.20, 0.30, 0.40], 0.0),
    ("layer2_p99_abs", "层 2 logit P99（绝对误差）", "0.350 = 量化基座", 0.28, 2.0,
     [0.5, 1.0, 1.5, 2.0], 0.3501590712940377),
    ("flips", "预测翻转数（vs float）", "23 = 量化基座", 12, 160,
     [25, 50, 75, 100, 125, 150], 23.0),
]


def hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def lighten(color, alpha=0.55):
    r, g, b = hex_rgb(color)
    return (int(255 - (255 - r) * alpha), int(255 - (255 - g) * alpha),
            int(255 - (255 - b) * alpha))


def load():
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    with REPLICATES.open(encoding="utf-8", newline="") as handle:
        reps = list(csv.DictReader(handle))
    contrasts = json.loads(CONTRASTS.read_text(encoding="utf-8"))
    return summary, reps, contrasts


def draw():
    summary, reps, contrasts = load()
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 27), "PN-E5  /  v0.3 PAIRED MULTI-SEED REPEATS  /  SYNTHETIC NONIDEALITY, REAL MNIST TEST",
         22, BLUE, bold=True)
    text(draw, (68, 62), "单种子负 ΔQ 不是结论：10 个固定阵列实例的配对重复",
         51, INK, bold=True)
    text(draw, (72, 132),
         "D2D 每 replicate 固定为一个阵列实例贯穿 10k 张测试；同 replicate 种子跨条件配对 · 均值 ± 95% bootstrap CI（20,000 次重采，n=10）",
         23, MUTED)
    text(draw, (72, 164),
         "条件于固定 784-64-10 权重与同一 10,000 张测试图；非芯片实测；此图不涉及能量。",
         22, MUTED)
    text(draw, (1400, 164),
         "菱形＋粗线 = 均值 ±95% CI；小圆点 = 10 个 replicate",
         22, MUTED)
    round_rect(draw, (1936, 37, 2330, 95), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1958, 48), "SYNTHETIC · 非实测芯片", 22, MOVE, bold=True)

    # label column and panels
    label_x = 72
    panel_specs = [(480, 560), (1090, 560), (1700, 600)]
    top = 238
    bottom = 1058
    row_centers = [432 + i * 74 for i in range(len(ORDER))]
    for i, (key, title, sub, xlo, xhi, ticks, baseline) in enumerate(PANELS):
        px, pw = panel_specs[i]
        round_rect(draw, (px, top, px + pw, bottom), radius=22, fill=PANEL, outline=BORDER,
                   width=2)
        text(draw, (px + 22, top + 13), title, 27, INK, bold=True)
        text(draw, (px + 22, top + 50), sub, 19, MUTED)
        gx1, gx2 = px + 52, px + pw - 28
        gy1, gy2 = top + 93, bottom - 45

        def sx(v):
            return gx1 + (v - xlo) / (xhi - xlo) * (gx2 - gx1)

        # vertical grid and ticks
        for tick in ticks:
            xx = sx(tick)
            draw.line([(xx, gy1), (xx, gy2)], fill="#E8E4DA", width=2)
            label = f"{tick:g}" if key != "delta_Q_pp" else f"{tick:+.2f}"
            if key == "delta_Q_pp" and tick == 0.0:
                label = "0"
            text(draw, (xx, gy2 + 10), label, 19, MUTED, anchor="ma")
        # baseline reference
        bx = sx(baseline)
        if key != "delta_Q_pp":
            for a in range(int(gy1), int(gy2), 16):
                draw.line([(bx, a), (bx, min(a + 8, gy2))], fill=NOISE, width=2)
        else:
            draw.line([(bx, gy1), (bx, gy2)], fill="#9CA6AC", width=2)
        # panel axis
        draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#95A0A7", width=2)

    # row guides and labels
    for idx, cid in enumerate(ORDER):
        yc = row_centers[idx]
        for px, pw in panel_specs:
            draw.line([(px + 30, yc), (px + pw - 28, yc)], fill="#F0EDE5", width=1)
        color = COLORS[cid]
        text(draw, (label_x, yc), LABELS[cid], 22, INK, bold=cid in ORDER[:3])
        if cid in ORDER[:3]:
            draw.ellipse((label_x - 18, yc + 8, label_x - 4, yc + 22), fill=color)
    # divider between main and component groups
    divider_y = (row_centers[2] + row_centers[3]) / 2
    draw.line([(72, divider_y), (2297, divider_y)], fill="#CFC9BC", width=2)

    # dots and error bars
    reps_by = {}
    for row in reps:
        reps_by.setdefault(row["condition"], []).append(row)
    for i, (key, title, sub, xlo, xhi, ticks, baseline) in enumerate(PANELS):
        px, pw = panel_specs[i]
        gx1, gx2 = px + 52, px + pw - 28
        for idx, cid in enumerate(ORDER):
            yc = row_centers[idx]
            vals = [float(r[key]) for r in reps_by[cid]]
            s = summary["conditions"][cid]["metrics"][key]
            # 10 replicate dots: offset vertically so identical points remain countable.
            for j, v in enumerate(vals):
                xx = gx1 + (v - xlo) / (xhi - xlo) * (gx2 - gx1)
                yy = yc + (j - 4.5) * 2.6
                draw.ellipse((xx - 2.5, yy - 2.5, xx + 2.5, yy + 2.5),
                             fill=lighten(COLORS[cid], 0.55))
            # CI bar and mean marker
            lo = gx1 + (s["ci_low"] - xlo) / (xhi - xlo) * (gx2 - gx1)
            hi = gx1 + (s["ci_high"] - xlo) / (xhi - xlo) * (gx2 - gx1)
            mean = gx1 + (s["mean"] - xlo) / (xhi - xlo) * (gx2 - gx1)
            draw.line([(lo, yc), (hi, yc)], fill=COLORS[cid], width=5)
            for xe in (lo, hi):
                draw.line([(xe, yc - 9), (xe, yc + 9)], fill=COLORS[cid], width=3)
            draw.polygon([(mean, yc - 9), (mean + 8, yc), (mean, yc + 9), (mean - 8, yc)],
                         fill=COLORS[cid], outline=BG)

    # bottom inference cards
    by, bh = 1082, 250
    round_rect(draw, (70, by, 2330, by + bh), radius=22, fill=PANEL, outline=BORDER, width=2)
    text(draw, (100, by + 16), "怎么读（n=10，区间跨阵列实例/噪声种子；固定测试集）",
         27, INK, bold=True)
    lines = [
        "• D2D+C2C：ΔQ 均值 −0.016 pp，95% CI [−0.036, +0.006] 跨 0；但 flips 比量化基座 +6.8 [4.4, 9.0]、层2 P99 +0.106 [0.096, 0.118]。top-1 持平/略升，不代表误差结构没变。",
        "• 读出噪声+非线性+漂移：ΔQ +0.346 pp [0.293, 0.396]，10/10 个 replicate 都掉点；全部同开：+0.321 pp [0.269, 0.376]。全部−读出组：ΔQ −0.025 pp [−0.089, 0.041]，但 P99 +0.019 [0.014, 0.024]。",
        "• 仅 D2D / 仅 C2C 的 ΔQ 约 −0.02/−0.03 pp，bootstrap CI  barely 低于 0（-0.031..-0.002 / -0.052..-0.013）；幅度小于 0.05 pp，可能是量化抖动，不能外推为“噪声让芯片更准”。仅非线性与仅漂移无随机项，10 个值完全相同，CI 宽 0。",
        "• CI 只覆盖模拟阵列实例/噪声变化，不覆盖换模型、换测试集或换工艺；这是 v0.3 联合固定实例重复，不是 v0.2 chunk 重采样 D2D 的复跑。",
    ]
    for i, line in enumerate(lines):
        text(draw, (100, by + 58 + i * 45), line, 20, INK)

    text(draw, (72, 1364),
         "来源：results/v0.3/paired_ci_summary.json / paired_ci_replicates.csv / paired_ci_contrasts.json · 10 fixed-array replicates · bootstrap 20,000 次 · 非芯片实测",
         19, MUTED)
    text(draw, (2328, 1364), "PN-E5 · v0.3", 19, MUTED, anchor="ra")

    img.save(OUTPUT, optimize=True)
    print("wrote", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    draw()
