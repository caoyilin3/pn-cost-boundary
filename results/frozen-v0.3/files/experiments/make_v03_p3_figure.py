"""PN-E8: v0.3 P3 write/refresh/drift ledger figure (S1 synthetic)."""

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
DATA = ROOT / "results" / "v0.3" / "p3_results.json"
OUTPUT = ROOT / "figures" / "PN-E8-v0.3-写入刷新漂移.png"

W, H = 2400, 1330
PASS = "#1D8A59"


def load():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    return data, data["refresh_points"], data["write_policies"]


def draw_left(draw, refresh):
    x, y, w, h = 70, 220, 1100, 745
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    text(draw, (x + 30, y + 24), "A｜漂移—刷新权衡：每 P 次读取整阵刷新", 30, INK, bold=True)
    text(draw, (x + 32, y + 68),
         "K=256,N=64 · B=1 · ADC/DAC=10 · 连续 1,000 次读取 · drift=2e-4/read；y=最坏一次读取的相对 L2",
         20, MUTED)

    gx1, gx2 = x + 92, x + w - 45
    gy1, gy2 = y + 180, y + 570
    xmax, ymax = 25000.0, 0.22

    def px(v):
        return gx1 + min(v, xmax) / xmax * (gx2 - gx1)

    def py(v):
        return gy2 - min(v, ymax) / ymax * (gy2 - gy1)

    # pass region y<=1%
    draw.rectangle((gx1, py(0.01), gx2, gy2), fill="#EDF5EF")
    for tick in (0, 0.05, 0.10, 0.15, 0.20):
        yy = py(tick)
        draw.line([(gx1, yy), (gx2, yy)], fill="#E3E0D6", width=2)
        text(draw, (gx1 - 12, yy), f"{int(tick*100)}%", 19, MUTED, anchor="rm")
    for tick in (0, 5000, 10000, 15000, 20000, 25000):
        xx = px(tick)
        draw.line([(xx, gy1), (xx, gy2)], fill="#EEEBE2", width=2)
        text(draw, (xx, gy2 + 20), f"{tick//1000}k" if tick else "0", 20, INK, anchor="ma")
    draw.line([(gx1, gy1), (gx1, gy2), (gx2, gy2)], fill="#95A0A7", width=3)
    text(draw, ((gx1 + gx2) / 2, gy2 + 53), "E_wr / 每次评估（pJ，线性轴）", 21, MUTED, anchor="ma")
    # one-percent threshold
    yy = py(0.01)
    for a in range(int(gx1), int(gx2), 20):
        draw.line([(a, yy), (min(a + 12, gx2), yy)], fill=NOISE, width=3)
    text(draw, (gx1 + 10, yy - 27), "最坏读数 ≤1%", 20, NOISE, bold=True)

    pts = sorted(refresh, key=lambda r: r["E_wr_pj"])
    coords = [(px(r["E_wr_pj"]), py(r["max_relative_l2"])) for r in pts]
    draw.line(coords, fill=BLUE, width=4, joint="curve")
    for (cx, cy), r in zip(coords, pts):
        ok = r["quality_pass_max_1pct"]
        color = PASS if ok else MOVE
        draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=color,
                     outline=BG, width=2)
    # The x=E_wr points crowd near the origin. Put the boundary values in a
    # compact side table instead of drawing ten overlapping point labels.
    box_x, box_y, box_w, box_h = gx1 + 318, gy1 + 20, 570, 252
    draw.rounded_rectangle((box_x, box_y, box_x + box_w, box_y + box_h), radius=12,
                           fill=PANEL, outline=BORDER, width=2)
    text(draw, (box_x + 16, box_y + 10), "关键刷新间隔（对应图中圆点）", 21, INK, bold=True)
    text(draw, (box_x + 18, box_y + 44), "P / 次", 19, MUTED, bold=True)
    text(draw, (box_x + 152, box_y + 44), "最大相对 L2", 19, MUTED, bold=True)
    text(draw, (box_x + 365, box_y + 44), "E_wr / pJ", 19, MUTED, bold=True)
    by_period = {str(r["refresh_period_reads"]): r for r in refresh}
    for i, p in enumerate(["1", "5", "10", "50", "100", "none"]):
        r = by_period[p]
        yy = box_y + 79 + i * 26
        plabel = "无刷新" if p == "none" else p
        ok = r["quality_pass_max_1pct"]
        text(draw, (box_x + 18, yy), plabel, 19, PASS if ok else INK, bold=ok)
        text(draw, (box_x + 152, yy), f"{r['max_relative_l2']*100:.2f}%", 19,
             PASS if ok else MOVE, bold=ok)
        text(draw, (box_x + 365, yy), f"{r['E_wr_pj']:,.1f}", 19, INK)
    text(draw, (x + 30, y + h - 78),
         "绿点=1000次读取中的最坏相对误差≤1%。点旁 P 为刷新间隔；要求的是最坏读数，而不是均值。",
         19, MUTED)
    text(draw, (x + 30, y + h - 47),
         "E_wr=refresh_fraction_per_eval × 物理单元数 × 1.44 pJ（R=1000静态；含验证/重试）。",
         19, MUTED)


def draw_right(draw, policies):
    x, y, w, h = 1210, 220, 1120, 745
    round_rect(draw, (x, y, x + w, y + h), radius=24, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 13), radius=8, fill=DARK)
    draw.rectangle((x, y + 8, x + w, y + 15), fill=PANEL)
    text(draw, (x + 30, y + 24), "B｜写入政策：E_wr 真正进账（B=32，每 batch）", 30, INK, bold=True)
    text(draw, (x + 32, y + 68),
         "三种模式 × 验证开/关；E_wr 的占比与事件账本逐项一致；初始化写入另计 E_setup/R。",
         20, MUTED)

    chosen = ["static_verify", "online_batch_u1", "online_batch_u10",
              "online_batch_u1_noverify", "online_sample_u1",
              "online_sample_u1_noverify"]
    by_id = {p["policy"]: p for p in policies}
    labels = {
        "static_verify": "static（验证开）",
        "online_batch_u1": "batch U=1",
        "online_batch_u10": "batch U=10",
        "online_batch_u1_noverify": "batch U=1（验证关）",
        "online_sample_u1": "sample U=1",
        "online_sample_u1_noverify": "sample U=1（验证关）",
    }
    gx1, gx2 = x + 280, x + w - 210
    gy = y + 145
    row_h = 73
    xmax = 17.0
    for tick in (0, 5, 10, 15):
        xx = gx1 + tick / xmax * (gx2 - gx1)
        draw.line([(xx, gy - 6), (xx, gy + row_h * len(chosen) - 20)], fill="#E8E4DA", width=2)
        text(draw, (xx, gy + row_h * len(chosen) + 3), f"{tick}%", 19, MUTED, anchor="ma")
    for i, pid in enumerate(chosen):
        p = by_id[pid]
        yy = gy + i * row_h
        share = p["E_wr_share"] * 100
        color = BLUE if pid.startswith("static") else (CONV if pid.startswith("online_batch") else MOVE)
        text(draw, (x + 26, yy + 3), labels[pid], 21, INK)
        end = gx1 + share / xmax * (gx2 - gx1)
        if share > 0:
            draw.rounded_rectangle((gx1, yy - 4, end, yy + 24), radius=5, fill=color)
        else:
            draw.line([(gx1, yy + 10), (gx1 + 5, yy + 10)], fill=color, width=3)
        text(draw, (x + 870, yy - 1), f"{share:.2f}%  ·  E_wr={p['E_wr_pj']:,.0f} pJ",
             19, INK)
    text(draw, ((gx1 + gx2) / 2, gy + row_h * len(chosen) + 36),
         "E_wr / 该 batch 模拟总能耗", 20, MUTED, anchor="ma")
    text(draw, (x + 30, y + h - 64),
         "静态+每10次评估整阵刷新：E_wr=2,359 pJ（占总能耗 0.06%）；online batch U=1（验证开）E_wr=23,593 pJ（0.56%）。",
         18, MUTED)
    text(draw, (x + 30, y + h - 36),
         "验证/重试关：每权重写入 1.44→1.00 pJ；online batch U=1 的 E_wr 降为 16,384 pJ。",
         18, MUTED)


def main():
    data, refresh, write_policies = load()
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    text(draw, (72, 28), "PN-E8  /  v0.3 P3 WRITE–REFRESH–DRIFT  /  SYNTHETIC SCENARIO S1", 22, BLUE, bold=True)
    text(draw, (68, 63), "把写入、刷新、漂移打开：E_wr不再是零",
         51, INK, bold=True)
    text(draw, (72, 133),
         "受控 GEMV，S1 合成能量 · 漂移使阵列权重逐个读取衰减；刷新费用通过 refresh_fraction_per_eval 进账 · 不含 SGD 训练准确率",
         23, MUTED)
    round_rect(draw, (1942, 36, 2330, 94), radius=28, fill="#F6E3D9", outline=MOVE, width=2)
    text(draw, (1964, 47), "SYNTHETIC · 非实测", 23, MOVE, bold=True)

    draw_left(draw, refresh)
    draw_right(draw, write_policies)

    bx, by, bw, bh = 70, 1000, 2260, 247
    round_rect(draw, (bx, by, bx + bw, by + bh), radius=22, fill=PANEL, outline=BORDER, width=2)
    text(draw, (bx + 30, by + 15), "读数：刷新不是免费的；不刷新也不是免费的",
         27, INK, bold=True)
    lines = [
        "• 无刷新时，1000 次读取末的相对 L2 为 20.3%。若要求最坏读数≤1%，这里需每 ≤5 次读取刷新；E_wr=4,719 pJ/次，E_total=137,253 pJ，比无刷新 132,535 pJ 多 3.6%。",
        "• 若只要求 1000 次读取的平均误差≤1%，每 10 次刷新即可（均值 0.98%、最坏 1.03%、E_wr=2,359 pJ/次）。两种质量口径都写出来，别只报对自己有利的那个。",
        "• 写入验证/重试：开=1.44 pJ/权重，关=1.00 pJ/权重；online batch U=1 的 E_wr 是 23,593→16,384 pJ。online sample U=1（B=32）为 754,975→524,288 pJ，验证约占该设置总能耗 15.2%→11.0%。",
        "• 在线行只是 WriteSchedule 的账本情景，权重不实际更新；无训练准确率/收敛结论。所有结果属于 S1 合成参数，不是芯片实测。",
    ]
    for i, line in enumerate(lines):
        text(draw, (bx + 32, by + 66 + i * 41), line, 21, INK)

    text(draw, (72, 1265),
         "来源：results/v0.3/p3_results.json / p3_refresh_points.csv / p3_write_policies.csv（v0.3 冻结后） · 能量全部为 S1 合成值，非实测。",
         20, MUTED)
    text(draw, (2328, 1265), "PN-E8 · v0.3", 20, MUTED, anchor="ra")

    img.save(OUTPUT, optimize=True)
    print("wrote", OUTPUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
