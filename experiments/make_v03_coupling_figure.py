"""PN-E6: v0.3 noise-energy coupling policy map (S1 synthetic energy)."""

from __future__ import annotations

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
DATA = ROOT / "results" / "v0.3" / "coupling_results.json"
OUTPUT = ROOT / "figures" / "PN-E6-v0.3-噪声能量耦合.png"

W, H = 2400, 1490
REGIME_ORDER = ["quantization", "random_read", "nonlinearity"]
REGIME_SUBTITLE = {
    "quantization": "DAC=8 · ADC=8 基座 · 无随机/非线性项",
    "random_read": "DAC=8 · ADC=10 基座 · C2C=0.008 / read=0.0005",
    "nonlinearity": "DAC=8 · ADC=10 基座 · I–V λ=0.015",
}
SUCCESS_RING = "#1D8A59"


def load_data():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    return data, data["points"]


def draw_legend(draw):
    y = 188
    x = 72
    draw.line([(x, y + 14), (x + 48, y + 14)], fill=BLUE, width=5)
    draw.ellipse((x + 19, y + 9, x + 29, y + 19), fill=BLUE)
    text(draw, (x + 58, y), "ADC 位宽 8→12", 21, MUTED)
    x += 300
    draw.line([(x, y + 14), (x + 48, y + 14)], fill=MOVE, width=5)
    draw.rectangle((x + 19, y + 9, x + 29, y + 19), fill=MOVE)
    text(draw, (x + 58, y), "重复读取 1→2→4→8→16", 21, MUTED)
    x += 470
    draw.polygon([(x + 24, y + 3), (x + 34, y + 14), (x + 24, y + 25), (x + 14, y + 14)],
                 fill=CONV)
    text(draw, (x + 44, y), "逐列仿射校准（一次，128 向量）", 21, MUTED)
    x += 480
    draw.ellipse((x + 14, y + 5, x + 32, y + 23), outline=SUCCESS_RING, width=3)
    text(draw, (x + 42, y), "双门通过", 21, MUTED)
    x += 180
    draw.line([(x, y + 14), (x + 18, y + 14)], fill=NOISE, width=3)
    draw.line([(x + 28, y + 14), (x + 46, y + 14)], fill=NOISE, width=3)
    text(draw, (x + 58, y), "金虚线：质量≤1% 与 E=1×数字基线", 21, MUTED)


def draw_panel(draw, data, points, regime, x, y):
    w, h = 740, 760
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    title = {
        "quantization": "A｜量化受限",
        "random_read": "B｜随机读出噪声受限",
        "nonlinearity": "C｜确定性非线性受限",
    }[regime]
    text(draw, (x + 32, y + 25), title, 31, INK, bold=True)
    text(draw, (x + 34, y + 70), REGIME_SUBTITLE[regime], 20, MUTED)

    ps = [p for p in points if p["regime"] == regime]
    by_policy = {p["policy"]: p for p in ps}
    gx1, gx2 = x + 86, x + w - 38
    gy1, gy2 = y + 180, y + h - 150
    xlo, xhi = 0.07, 6.0
    ylo, yhi = 0.0038, 0.055

    def sx(v):
        return gx1 + (math.log10(v) - math.log10(xlo)) / (math.log10(xhi) - math.log10(xlo)) * (gx2 - gx1)

    def sy(v):
        v = min(max(v, ylo), yhi)
        return gy2 - (math.log10(v) - math.log10(ylo)) / (math.log10(yhi) - math.log10(ylo)) * (gy2 - gy1)

    # Feasible region: x<1 (cheaper than digital baseline) and y<1%.
    draw.rectangle((gx1, sy(0.01), sx(1.0), gy2), fill="#EDF5EF")
    text(draw, (gx1 + 10, sy(0.01) - 29), "双门可行区", 20, SUCCESS_RING, bold=True)

    yticks = [(0.005, "0.5%"), (0.01, "1%"), (0.02, "2%"), (0.05, "5%")]
    for val, lab in yticks:
        yy = sy(val)
        draw.line([(gx1, yy), (gx2, yy)], fill="#DFE3DD", width=2)
        text(draw, (gx1 - 12, yy), lab, 19, MUTED, anchor="rm")
    for val, lab in [(0.1, "0.1"), (0.3, "0.3"), (1.0, "1"), (3.0, "3"), (6.0, "6")]:
        xx = sx(val)
        draw.line([(xx, gy1), (xx, gy2)], fill="#ECE9E0", width=2)
        text(draw, (xx, gy2 + 22), lab, 21, INK, anchor="ma")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#96A1A8", width=3)
    # thresholds
    for p1, p2 in (((gx1, sy(0.01)), (gx2, sy(0.01))),
                   ((sx(1.0), gy1), (sx(1.0), gy2))):
        # dashed line helper
        x1, y1 = p1
        x2, y2 = p2
        length = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        pos = 0.0
        while pos < length:
            e = min(pos + 12, length)
            draw.line([(x1 + ux * pos, y1 + uy * pos), (x1 + ux * e, y1 + uy * e)],
                      fill=NOISE, width=3)
            pos += 20
    text(draw, ((gx1 + gx2) / 2, gy2 + 53), "总能量 / 数字基线（对数轴）", 20, MUTED,
         anchor="ma")

    # ADC-bit series: collect exact ADC-bits points; base replaces one of them.
    adc_pts = sorted(
        [p for p in ps if p["repeats"] == 1 and not p["calibration"]],
        key=lambda p: p["adc_bits"],
    )
    # Some regimes do not have a distinct adc_8 label if it coincides with base; dedupe by bits.
    dedup = {}
    for p in adc_pts:
        dedup.setdefault(p["adc_bits"], p)
    adc_pts = [dedup[b] for b in sorted(dedup)]

    def line_series(selected, color, marker, *, label=None):
        coords = [(sx(p["E_policy_total_pj"] / p["E_digital_baseline_pj"]),
                   sy(p["relative_l2_error"])) for p in selected]
        draw.line(coords, fill=color, width=4, joint="curve")
        for (px, py), p in zip(coords, selected):
            if marker == "circle":
                draw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=color)
            elif marker == "square":
                draw.rectangle((px - 5, py - 5, px + 5, py + 5), fill=color)
            elif marker == "diamond":
                draw.polygon([(px, py - 7), (px + 7, py), (px, py + 7), (px - 7, py)], fill=color)
            if p.get("both_gates"):
                draw.ellipse((px - 10, py - 10, px + 10, py + 10),
                             outline=SUCCESS_RING, width=3)

    line_series(adc_pts, BLUE, "circle")
    repeat_pts = [by_policy["base"]] + [by_policy[f"repeat_{r}"] for r in (2, 4, 8, 16)]
    line_series(repeat_pts, MOVE, "square")
    line_series([by_policy["calibration_128"]], CONV, "diamond")

    # Small caption below the panel.
    ch = data["cheapest_success"][regime]
    if ch is None:
        cap = "质量≤1%：在此单动作政策集中无可行点"
    else:
        status = "双门过" if ch["both_gates"] else "质量过、能量门不过"
        cap = f"最低代价达标：{ch['policy']} · {ch['error']*100:.2f}% · {ch['E_policy_total_pj']/1e3:.1f}k pJ · {status}"
    text(draw, (x + 30, y + h - 38), cap, 19, MUTED)


def main():
    data, points = load_data()
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 28), "PN-E6  /  v0.3 NOISE–ENERGY COUPLING  /  SYNTHETIC SCENARIO S1",
         22, BLUE, bold=True)
    text(draw, (68, 64), "精度不够时，修哪一条？误差和总账要一起看",
         51, INK, bold=True)
    text(draw, (72, 133),
         "受控 GEMV · K=256,N=64 · 64 个测试向量 · 每向量 B=1 · 质量目标 相对 L2 ≤1% · 点=一次动作后的总能耗/数字基线",
         23, MUTED)
    round_rect(draw, (1942, 36, 2330, 94), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1964, 47), "SYNTHETIC · 非实测", 23, MOVE, bold=True)
    draw_legend(draw)

    y0 = 238
    for i, regime in enumerate(REGIME_ORDER):
        draw_panel(draw, data, points, regime, 70 + i * 760, y0)

    # bottom inference strip
    bx, by, bw, bh = 70, 1024, 2260, 352
    round_rect(draw, (bx, by, bx + bw, by + bh), radius=22, fill=PANEL, outline=BORDER, width=2)
    text(draw, (bx + 30, by + 16), "读数：不是“精度不够就加位数”；要先看是什么限制了精度",
         28, INK, bold=True)
    lines = [
        "• 量化受限（A）：ADC 8→10 bit 使误差 3.20%→0.90%，E 40.4k→117.2k pJ，双门通过；再升到 12 bit，E 424.4k pJ 已超过数字基线 404.7k。",
        "• 随机读出受限（B）：ADC 10→12 bit 几乎不降误差（2.64%→2.54%）；重复读 16 次才到 0.78%，但 E 1.66M pJ = 4.10× 基线，质量过、能量门不过。",
        "• 确定性非线性受限（C）：升位数与重复读都无效；128 向量逐列仿射校准把误差 1.31%→0.95%，均摊额外 +14.9k pJ/次，总 E 132.1k pJ（0.33× 基线），双门通过。",
        "• 校准是一次性模拟输出校准，均摊 R=1000；它不消除随机噪声。未做全局最优搜索；每个动作只作单因子展开。所有能量系 S1 合成值。",
    ]
    for i, line in enumerate(lines):
        text(draw, (bx + 32, by + 72 + i * 43), line, 22, INK)

    text(draw, (72, 1410),
         "来源：results/v0.3/coupling_results.json / coupling_points.csv（v0.3，冻结后） · 质量来自受控 GEMV 的相对 L2 误差 · 无实测数据。",
         20, MUTED)
    text(draw, (2328, 1410), "PN-E6 · v0.3", 20, MUTED, anchor="ra")

    img.save(OUTPUT, optimize=True)
    print("wrote", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
