"""Draw PN-E4: post-freeze MNIST error-source ablation and energy attribution.

Reads results/mnist_ablation_results.json. The task accuracies are on real MNIST;
all energy numbers are the S1 synthetic energy scenario. The figure carries a
SYNTHETIC label.
"""

from __future__ import annotations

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
DATA = RESULTS / "mnist_ablation_results.json"
OUTPUT = ROOT / "figures" / "PN-E4-MNIST消融与误差归因.png"

W, H = 2400, 1590
MAIN_LABELS = {
    "quant_only": "8-bit 量化基座",
    "d2d_c2c": "+ D2D / C2C",
    "read_nl_drift": "+ 读出噪声/非线性/漂移",
    "all": "全部同开",
}
MAIN_ORDER = ["quant_only", "d2d_c2c", "read_nl_drift", "all"]
COMPONENT_ORDER = ["read_noise_only", "drift_only", "iv_nonlinearity_only",
                   "d2d_only", "c2c_only", "quant_only"]
COMPONENT_LABELS = {
    "read_noise_only": "仅读出噪声",
    "drift_only": "仅漂移",
    "iv_nonlinearity_only": "仅 I–V 非线性",
    "d2d_only": "仅 D2D",
    "c2c_only": "仅 C2C",
    "quant_only": "量化基座",
}
COMPONENT_COLORS = {
    "read_noise_only": CONV,
    "drift_only": NOISE,
    "iv_nonlinearity_only": ACT,
    "d2d_only": MOVE,
    "c2c_only": "#72889A",
    "quant_only": "#9AA6AC",
}


def load_data():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    conditions = {c["id"]: c for c in data["conditions"]}
    return data, conditions


def small_legend(draw, x, y, color, label):
    draw.rounded_rectangle((x, y + 3, x + 24, y + 27), radius=4, fill=color)
    text(draw, (x + 34, y), label, 21, MUTED)


def draw_main_panel(draw, data, conditions):
    x, y, w, h = 70, 220, 1070, 760
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    text(draw, (x + 30, y + 25), "A｜分组消融：逐层 P99 / float RMS", 31, INK, bold=True)
    text(draw, (x + 32, y + 70),
         "主条件都从冻结 v0.2 的 8-bit 量化基座出发，只增加指定的一组非理想性。",
         21, MUTED)

    small_legend(draw, x + w - 420, y + 108, ACT, "层 1：ReLU 后 hidden")
    small_legend(draw, x + w - 420, y + 144, CONV, "层 2：logits（含偏置）")

    gx1, gx2 = x + 85, x + w - 35
    gy1, gy2 = y + 210, y + 610
    ymax = 35.0

    def ym(v):
        return gy2 - (v / ymax) * (gy2 - gy1)

    for tick in (0, 10, 20, 30):
        yy = ym(tick)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E8E4DA", width=2)
        text(draw, (gx1 - 12, yy), f"{tick}%", 20, MUTED, anchor="rm")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#96A1A8", width=3)

    step = (gx2 - gx1) / len(MAIN_ORDER)
    bw = 78
    for i, cid in enumerate(MAIN_ORDER):
        cx = gx1 + (i + 0.5) * step
        c = conditions[cid]
        l1 = c["metrics"]["layer1_hidden"]["p99_abs_over_float_rms"] * 100
        l2 = c["metrics"]["layer2_logits"]["p99_abs_over_float_rms"] * 100
        for offset, value, color in ((-bw / 2 - 5, l1, ACT), (bw / 2 + 5, l2, CONV)):
            left = cx + offset - bw / 2
            top = ym(value)
            draw.rectangle((left, top, left + bw, gy2), fill=color)
            draw.rectangle((left, top, left + bw, gy2), outline="#59636A", width=2)
            text(draw, (left + bw / 2, top - 8), f"{value:.1f}%", 20, INK,
                 bold=True, anchor="md")
        text(draw, (cx, gy2 + 22), MAIN_LABELS[cid], 21, INK, anchor="ma")

    text(draw, (x + 32, y + 703),
         "P99 = |候选−float64 参考| 的 99 分位，跨 10,000 测试样本×该层单元；再除 float 输出的 RMS。",
         19, MUTED)


def draw_component_panel(draw, conditions):
    x, y, w, h = 1180, 220, 1150, 760
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    text(draw, (x + 30, y + 25), "B｜单因子：第二层 logit P99 与任务 ΔQ", 31, INK, bold=True)
    text(draw, (x + 32, y + 70),
         "只增加一个因子；ΔQ = acc_float − acc_cond，正=掉点，负=该随机抽样里略升。",
         20, MUTED)

    gx1, gx2 = x + 255, x + 840
    gy = y + 156
    row_h = 76
    xmax = 2.0

    for tick in (0.0, 0.5, 1.0, 1.5, 2.0):
        xx = gx1 + tick / xmax * (gx2 - gx1)
        draw.line([(xx, gy - 8), (xx, gy + row_h * len(COMPONENT_ORDER) - 14)],
                  fill="#E8E4DA", width=2)
        text(draw, (xx, gy + row_h * len(COMPONENT_ORDER) + 6), f"{tick:.1f}", 20, MUTED,
             anchor="ma")
    text(draw, ((gx1 + gx2) / 2, gy + row_h * len(COMPONENT_ORDER) + 40),
         "层 2 logit P99（绝对值，越低越好）", 20, MUTED, anchor="ma")

    for i, cid in enumerate(COMPONENT_ORDER):
        c = conditions[cid]
        yy = gy + i * row_h
        value = c["metrics"]["layer2_logits"]["p99_abs"]
        dq = c["metrics"]["delta_Q_percentage_points"]
        color = COMPONENT_COLORS[cid]
        text(draw, (x + 28, yy + 8), COMPONENT_LABELS[cid], 22, INK)
        end = gx1 + min(value, xmax) / xmax * (gx2 - gx1)
        draw.rounded_rectangle((gx1, yy + 4, end, yy + 38), radius=6, fill=color,
                               outline="#5F6970", width=1)
        text(draw, (x + 868, yy + 5),
             f"P99 {value:.3f}   ΔQ {dq:+.2f}pp", 20, INK)
def draw_energy_panel(draw, data):
    x, y, w, h = 70, 1015, 2260, 450
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    text(draw, (x + 30, y + 18),
         "C｜1.953× 从哪里来：噪声开关不改任何能耗项，差额几乎全是转换账单",
         31, INK, bold=True)
    text(draw, (x + 32, y + 62),
         "batch=100、R=1000、static_inference；所有主条件的 E_analog_total 与 E_digital_total 完全相同。",
         21, MUTED)

    ea = data["energy_attribution"]
    blocks = [
        ("数字基线 E_D", f"{ea['digital_total_pj']/1e6:.3f} M pJ", "3.276 M pJ", BLUE),
        ("+ E_conv", f"+{ea['analog_components_pj']['conv']/1e6:.3f} M pJ", "+4.863 M pJ", CONV),
        ("− E_act saving", f"−{ea['delta_terms_pj']['act_saving']/1e6:.3f} M pJ", "−0.927 M pJ", ACT),
        ("− E_mov saving", f"−{ea['delta_terms_pj']['move_saving']/1e6:.3f} M pJ", "−0.812 M pJ", MOVE),
        ("+ setup/R", f"+{ea['delta_terms_pj']['setup_amortized_difference']/1e3:.3f} k pJ", "+0.000073 M pJ", NOISE),
        ("模拟候选 E_A", f"{ea['analog_total_pj']/1e6:.3f} M pJ", "1.953× E_D", INK),
    ]
    bx = x + 30
    by = y + 114
    bw = 338
    bh = 156
    gap = 21
    for i, (label, value, sub, color) in enumerate(blocks):
        xx = bx + i * (bw + gap)
        round_rect(draw, (xx, by, xx + bw, by + bh), radius=16,
                   fill="#F8F6EF", outline=BORDER, width=2)
        draw.rounded_rectangle((xx + 16, by + 18, xx + 22, by + 48), radius=3, fill=color)
        text(draw, (xx + 34, by + 17), label, 22, MUTED, bold=True)
        text(draw, (xx + 18, by + 58), value, 29, INK, bold=True)
        text(draw, (xx + 18, by + 106), sub, 20, MUTED)
    text(draw, (x + 32, y + 303),
         f"净增 +{ea['delta_total_pj']/1e6:.3f} M pJ；转换占模拟总能耗 {ea['conversion_share_of_analog']*100:.1f}%；"
         f"χ_C={data['conditions'][0]['energy_batch100_pj']['chi_C']:.3f}，收益门不过。",
         23, INK, bold=True)
    text(draw, (x + 32, y + 342),
         "D2D / C2C / 读出噪声 / I–V 非线性 / 漂移全开或全关：ΔE_total = 0 pJ；它们只改精度与 logit 分布，"
         "v0.2 未把这些非理想性折算成额外转换能耗。",
         22, MUTED)
    # Explicit high-precision isolation footnote.
    hp = data["supplemental_conditions"][0]
    text(draw, (x + 32, y + 382),
         f"字面“只留 DAC/ADC 8-bit”的高精度端口隔离：P99(L2)={hp['metrics']['layer2_logits']['p99_abs']:.3f}，"
         f"ΔQ={hp['metrics']['delta_Q_percentage_points']:+.2f}pp；它换了 24-bit 端口，不等于 1.953× 配置。",
         21, MUTED)
    text(draw, (x + 32, y + 415),
         "Note: strict single-run ablation, no confidence intervals; D2D is resampled per 250-sample chunk, so a small negative ΔQ is sampling variation, not evidence of improvement.",
         18, MUTED)


def main():
    data, conditions = load_data()
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 29), "PN-E4  /  POST-FREEZE MNIST ABLATION  /  SYNTHETIC ENERGY × REAL MNIST ACCURACY",
         22, BLUE, bold=True)
    text(draw, (68, 64), "精度持平，不代表误差没变：把 1.953× 与 P99 分开归因",
         51, INK, bold=True)
    text(draw, (72, 134),
         "784–64–10 MLP · 10,000 张 MNIST 测试图 · 主条件从 v0.2 8-bit 基座只增加指定非理想性 · 单次固定种子",
         24, MUTED)
    round_rect(draw, (1938, 38, 2330, 95), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1962, 49), "SYNTHETIC ENERGY · 非实测", 22, MOVE, bold=True)

    draw_main_panel(draw, data, conditions)
    draw_component_panel(draw, conditions)
    draw_energy_panel(draw, data)

    # extra explanatory footnote in component panel (outside helper to keep layout local)
    text(draw, (1210, 924),
         "P99 主要随读出噪声、漂移与 I–V 非线性上升；top-1 准确率仍可能持平甚至略升。",
         21, MUTED)
    text(draw, (1210, 957),
         "P99/ΔQ 是误差归因，不是任务排行榜；ΔQ 的随机抖动在此单次消融中约为千分之几。",
         21, MUTED)

    text(draw, (72, 1508),
         "来源：results/mnist_ablation_results.json / mnist_ablation_conditions.csv（冻结后追加） · 层级为 784→64→10 MLP · 三面板均属 S1 合成能量口径。",
         20, MUTED)
    text(draw, (2328, 1508), "PN-E4 · post-freeze", 20, MUTED, anchor="ra")

    img.save(OUTPUT, optimize=True)
    print("wrote", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
