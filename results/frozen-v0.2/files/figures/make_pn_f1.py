"""Draw PN-F1: a dataflow-first map of NMC / PIM / CIM.

Dependencies: Pillow only. Coordinates are in final-image pixels (2400 x 1600).
The figure is a schematic, not a physical floorplan. Run from any directory:

    python figures/make_pn_f1.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "PN-F1-架构层级与代价.png"

W, H = 2400, 1600
BG = "#F5F2EA"
PANEL = "#FFFDF8"
INK = "#192A3A"
MUTED = "#5D6B76"
BORDER = "#D6D1C5"
MOVE = "#CC5835"        # operand / result movement
MOVE_FILL = "#F8E2D8"
CONV = "#7652A4"        # DAC / ADC / quantization
CONV_FILL = "#EEE7F5"
ACT = "#147E78"         # arithmetic locus
ACT_FILL = "#E5F1ED"
NOISE = "#B78121"       # noise / physical non-idealities
NOISE_FILL = "#F8EEDB"
BLUE = "#275D86"
BLUE_FILL = "#E8F0F5"
DARK = "#172737"

_REGULAR_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]
_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]
_font_cache: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    candidates = _BOLD_CANDIDATES if bold else _REGULAR_CANDIDATES
    path = next((p for p in candidates if Path(p).exists()), None)
    if path is None:
        raise FileNotFoundError("No CJK font found; add a font path to the candidates.")
    _font_cache[key] = ImageFont.truetype(path, size=size)
    return _font_cache[key]


def round_rect(draw: ImageDraw.ImageDraw, box, radius=22, fill=PANEL, outline=BORDER, width=2):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text(draw: ImageDraw.ImageDraw, xy, s: str, size: int, fill=INK,
         bold: bool = False, anchor: str = "la"):
    draw.text(xy, s, font=font(size, bold), fill=fill, anchor=anchor)


def arrow_head(draw: ImageDraw.ImageDraw, start, end, color, head=19):
    x1, y1 = start
    x2, y2 = end
    ang = math.atan2(y2 - y1, x2 - x1)
    wing = head * 0.55
    p1 = (x2, y2)
    p2 = (x2 - head * math.cos(ang) + wing * math.sin(ang),
          y2 - head * math.sin(ang) - wing * math.cos(ang))
    p3 = (x2 - head * math.cos(ang) - wing * math.sin(ang),
          y2 - head * math.sin(ang) + wing * math.cos(ang))
    draw.polygon([p1, p2, p3], fill=color)


def arrow(draw: ImageDraw.ImageDraw, points, color=MOVE, width=6, head=19, dash=None):
    pts = [(float(x), float(y)) for x, y in points]
    for a, b in zip(pts[:-1], pts[1:]):
        if dash:
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length == 0:
                continue
            dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            pos = 0.0
            on, off = dash
            while pos < length:
                seg_end = min(pos + on, length)
                draw.line([(a[0] + dx * pos, a[1] + dy * pos),
                           (a[0] + dx * seg_end, a[1] + dy * seg_end)],
                          fill=color, width=width)
                pos += on + off
        else:
            draw.line([a, b], fill=color, width=width)
    if len(pts) >= 2:
        arrow_head(draw, pts[-2], pts[-1], color, head=head)


def dashed_box(draw: ImageDraw.ImageDraw, box, radius=24, fill=None,
               outline="#8197A8", width=3, dash=14):
    # Draw the fill first; Pillow has no true dashed rounded rectangle.
    if fill is not None:
        draw.rounded_rectangle(box, radius=radius, fill=fill)
    x1, y1, x2, y2 = box
    r = radius
    # straight sides (dashes)
    def dseg(a, b):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        if length == 0:
            return
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        p = 0.0
        while p < length:
            q = min(p + dash, length)
            draw.line([(a[0] + ux * p, a[1] + uy * p),
                       (a[0] + ux * q, a[1] + uy * q)], fill=outline, width=width)
            p += dash * 1.8

    dseg((x1 + r, y1), (x2 - r, y1))
    dseg((x1 + r, y2), (x2 - r, y2))
    dseg((x1, y1 + r), (x1, y2 - r))
    dseg((x2, y1 + r), (x2, y2 - r))
    # rounded corners: only the quarter of each corner circle that belongs to the box
    corners = [
        ((x1, y1, x1 + 2 * r, y1 + 2 * r), 180, 270),       # top-left
        ((x2 - 2 * r, y1, x2, y1 + 2 * r), 270, 360),       # top-right
        ((x2 - 2 * r, y2 - 2 * r, x2, y2), 0, 90),           # bottom-right
        ((x1, y2 - 2 * r, x1 + 2 * r, y2), 90, 180),         # bottom-left
    ]
    for bounds, start, end in corners:
        draw.arc(bounds, start, end, fill=outline, width=width)


def label(draw: ImageDraw.ImageDraw, xy, s: str, size=21, fg=INK, bg=BG,
          bold: bool = False, pad=6, anchor="la"):
    x, y = xy
    f = font(size, bold)
    bounds = draw.textbbox((x, y), s, font=f, anchor=anchor)
    x1, y1, x2, y2 = bounds
    draw.rounded_rectangle((x1 - pad, y1 - pad // 2, x2 + pad, y2 + pad // 2),
                           radius=6, fill=bg)
    draw.text((x, y), s, font=f, fill=fg, anchor=anchor)


def memory_grid(draw, x, y, cols, rows, cw, ch, gx, gy,
                fill="#D2E7DF", outline="#6CA59A"):
    for r in range(rows):
        for c in range(cols):
            xx = x + c * (cw + gx)
            yy = y + r * (ch + gy)
            draw.rounded_rectangle((xx, yy, xx + cw, yy + ch), radius=6,
                                   fill=fill, outline=outline, width=2)


def panel_shell(draw, x, y, w, h):
    round_rect(draw, (x, y, x + w, y + h), radius=26, fill=PANEL, outline=BORDER, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 14), radius=8, fill=INK)
    # square off the lower edge of the colored tab
    draw.rectangle((x, y + 9, x + w, y + 15), fill=PANEL)


def verdict(draw, x, y, heading, lines, accent):
    round_rect(draw, (x, y, x + 680, y + 150), radius=16, fill="#F0EEE5",
               outline="#D7D1C3", width=2)
    draw.rounded_rectangle((x + 2, y + 15, x + 8, y + 64), radius=3, fill=accent)
    text(draw, (x + 22, y + 12), heading, 23, INK, bold=True)
    for i, line in enumerate(lines):
        text(draw, (x + 22, y + 48 + i * 31), line, 21, INK)


def draw_legend(draw):
    # compact legend in the top-right corner (two rows)
    y1, y2 = 45, 94
    draw.line([(1730, y1 + 16), (1768, y1 + 16)], fill=MOVE, width=7)
    arrow_head(draw, (1730, y1 + 16), (1782, y1 + 16), MOVE, 17)
    text(draw, (1799, y1), "搬运：操作数 / 结果", 23, MUTED)

    draw.rounded_rectangle((2062, y1 + 3, 2088, y1 + 29), radius=5,
                           fill=CONV_FILL, outline=CONV, width=4)
    text(draw, (2100, y1), "转换：DAC / ADC / 量化", 23, MUTED)

    draw.rounded_rectangle((1730, y2 + 2, 1758, y2 + 30), radius=7,
                           fill=ACT_FILL, outline=ACT, width=4)
    text(draw, (1772, y2), "MAC 运算", 23, MUTED)

    draw.rounded_rectangle((1918, y2 + 6, 1947, y2 + 26), radius=5,
                           fill=NOISE_FILL, outline=NOISE, width=3)
    text(draw, (1960, y2), "噪声 · 写入 · 非理想性", 23, MUTED)

    # a short dashed line for the system boundary
    for a in range(2200, 2262, 16):
        draw.line([(a, y2 + 17), (a + 9, y2 + 17)], fill="#8197A8", width=3)
    text(draw, (2272, y2), "边界", 23, MUTED)


def draw_panel_nmc(draw, x, y):
    panel_shell(draw, x, y, 740, 905)
    text(draw, (x + 42, y + 50), "F1", 70, INK, bold=True)
    text(draw, (x + 170, y + 57), "NMC｜近存计算", 42, INK, bold=True)
    text(draw, (x + 172, y + 112), "距离近了；算术仍由独立单元完成。", 26, MUTED)
    draw.line([(x + 42, y + 162), (x + 696, y + 162)], fill=BORDER, width=2)

    dashed_box(draw, (x + 30, y + 186, x + 710, y + 706), radius=22,
               fill="#F8F7F2", outline="#8197A8", width=3, dash=13)
    text(draw, (x + 52, y + 202), "近存域（存储叠层之外，同一封装 / 紧邻）", 23, BLUE)

    # passive memory array
    round_rect(draw, (x + 58, y + 262, x + 320, y + 544), radius=18,
               fill=ACT_FILL, outline=ACT, width=4)
    text(draw, (x + 189, y + 284), "存储阵列", 30, INK, bold=True, anchor="ma")
    memory_grid(draw, x + 84, y + 334, 6, 5, 29, 27, 6, 6)
    text(draw, (x + 189, y + 508), "被动状态 / 按地址存取", 21, MUTED, anchor="ma")

    # independent compute engine
    round_rect(draw, (x + 430, y + 298, x + 682, y + 500), radius=18,
               fill="#DDF0EC", outline=ACT, width=5)
    text(draw, (x + 556, y + 318), "独立近存引擎", 29, INK, bold=True, anchor="ma")
    text(draw, (x + 556, y + 369), "MAC · ALU", 34, ACT, bold=True, anchor="ma")
    text(draw, (x + 556, y + 417), "读入 → 运算 → 写回", 22, INK, anchor="ma")
    text(draw, (x + 556, y + 455), "存储不参与算术", 22, MUTED, anchor="ma")

    # read / write-back paths
    arrow(draw, [(x + 324, y + 358), (x + 425, y + 358)], MOVE, width=7, head=20)
    label(draw, (x + 374, y + 322), "全部读入", 21, MOVE, bg="#F8F7F2", anchor="ma")
    arrow(draw, [(x + 426, y + 462), (x + 324, y + 462)], MOVE, width=7, head=20)
    label(draw, (x + 374, y + 478), "结果写回", 21, MOVE, bg="#F8F7F2", anchor="ma")

    text(draw, (x + 60, y + 584), "仍发生：阵列 → 独立引擎 → 阵列的逐原语往返", 23, INK)
    text(draw, (x + 60, y + 622), "被省去：主机可见的那一次整次往返", 23, MOVE)
    text(draw, (x + 60, y + 661), "若没有专用近存引擎，只是 GPU + HBM + 大 SRAM：仍然是 F0。", 20, MUTED)

    verdict(draw, x + 30, y + 724, "F1 的判定记录", [
        "• 结构门：MAC 在近存引擎，主机级整次往返被消去",
        "• 仍记账：阵列→引擎、写回、控制与格式转换",
        "• 存储参与运算？否；它仍是被动状态容器。",
    ], ACT)


def draw_panel_pim(draw, x, y):
    panel_shell(draw, x, y, 740, 905)
    text(draw, (x + 42, y + 50), "F2", 70, INK, bold=True)
    text(draw, (x + 170, y + 57), "PIM｜存内处理", 42, INK, bold=True)
    text(draw, (x + 172, y + 112), "处理单元进了存储堆叠；路径仍是显式读—算—写。", 25, MUTED)
    draw.line([(x + 42, y + 162), (x + 696, y + 162)], fill=BORDER, width=2)

    # host outside the stack
    round_rect(draw, (x + 250, y + 170, x + 490, y + 224), radius=14,
               fill=BLUE_FILL, outline=BLUE, width=3)
    text(draw, (x + 370, y + 180), "主机 / SoC", 26, INK, bold=True, anchor="ma")
    arrow(draw, [(x + 370, y + 226), (x + 370, y + 250)], BLUE, width=4, head=15)
    text(draw, (x + 388, y + 221), "命令 / I/O（非逐 MAC 往返）", 20, BLUE)

    dashed_box(draw, (x + 30, y + 252, x + 710, y + 708), radius=22,
               fill="#F8F7F2", outline="#8197A8", width=3, dash=13)
    text(draw, (x + 52, y + 264), "存储堆叠边界（HBM2-PIM 类；非唯一形态）", 23, BLUE)

    # memory die
    round_rect(draw, (x + 56, y + 316, x + 306, y + 598), radius=18,
               fill=ACT_FILL, outline=ACT, width=4)
    text(draw, (x + 181, y + 328), "存储晶圆 / 阵列", 25, INK, bold=True, anchor="ma")
    memory_grid(draw, x + 92, y + 374, 5, 4, 31, 31, 10, 8)
    text(draw, (x + 181, y + 542), "被动、可寻址的状态", 21, MUTED, anchor="ma")

    # PIM processing unit
    round_rect(draw, (x + 405, y + 332, x + 686, y + 562), radius=18,
               fill="#DDF0EC", outline=ACT, width=5)
    text(draw, (x + 545, y + 350), "存储侧处理单元（PE）", 25, INK, bold=True, anchor="ma")
    text(draw, (x + 545, y + 400), "MAC · 累加", 34, ACT, bold=True, anchor="ma")
    text(draw, (x + 545, y + 449), "PIM 逻辑在存储堆叠内", 22, INK, anchor="ma")
    text(draw, (x + 545, y + 487), "独立算术单元（非阵列内）", 20, MUTED, anchor="ma")
    text(draw, (x + 545, y + 524), "显式读 → 算 → 写", 23, INK, anchor="ma")

    arrow(draw, [(x + 310, y + 392), (x + 401, y + 392)], MOVE, width=7, head=20)
    label(draw, (x + 356, y + 354), "阵列读出", 21, MOVE, bg="#F8F7F2", anchor="ma")
    arrow(draw, [(x + 402, y + 492), (x + 310, y + 492)], MOVE, width=7, head=20)
    label(draw, (x + 356, y + 508), "结果写回", 21, MOVE, bg="#F8F7F2", anchor="ma")

    text(draw, (x + 58, y + 612), "省去：主机可见的逐原语往返", 23, MOVE)
    text(draw, (x + 58, y + 650), "仍在：阵列 → PE → 阵列的显式读—算—写", 23, INK)

    verdict(draw, x + 30, y + 724, "F2 的判定记录", [
        "• 结构门：MAC 单元进入存储堆叠，PE 仍是独立算术",
        "• 仍记账：阵列内读出/总线、写回、刷新与局部搬运",
        "• 存储参与运算？否。存储只提供被显式读出的状态。",
    ], ACT)


def draw_panel_cim(draw, x, y):
    panel_shell(draw, x, y, 740, 905)
    text(draw, (x + 42, y + 50), "F3", 70, INK, bold=True)
    text(draw, (x + 170, y + 57), "CIM｜存内计算", 42, INK, bold=True)
    text(draw, (x + 172, y + 112), "乘与加进入阵列；转换和写入并没有消失。", 26, MUTED)
    draw.line([(x + 42, y + 162), (x + 696, y + 162)], fill=BORDER, width=2)

    # digital input -> DAC
    round_rect(draw, (x + 55, y + 174, x + 238, y + 226), radius=13,
               fill=BLUE_FILL, outline=BLUE, width=2)
    text(draw, (x + 146, y + 185), "数字输入 x", 24, INK, bold=True, anchor="ma")
    arrow(draw, [(x + 146, y + 228), (x + 146, y + 250)], CONV, width=4, head=14)
    round_rect(draw, (x + 55, y + 252, x + 310, y + 318), radius=13,
               fill=CONV_FILL, outline=CONV, width=4)
    text(draw, (x + 74, y + 256), "DAC · b_in", 25, CONV, bold=True)
    text(draw, (x + 286, y + 284), "输入量化 / 驱动", 19, CONV, anchor="ra")

    # the array boundary
    dashed_box(draw, (x + 30, y + 335, x + 710, y + 588), radius=20,
               fill="#F8F7F2", outline="#8197A8", width=3, dash=13)
    text(draw, (x + 52, y + 342), "存储阵列内：乘与加不离开阵列", 23, BLUE)

    # noise callout
    round_rect(draw, (x + 392, y + 373, x + 692, y + 425), radius=10,
               fill=NOISE_FILL, outline=NOISE, width=2)
    text(draw, (x + 406, y + 376), "非理想项：ΔG · 漂移 · I–V 非线性", 18, "#6E4A10")
    text(draw, (x + 406, y + 401), "IR drop · 潜行 · 串扰 · 读出噪声", 18, "#6E4A10")

    # analog trunk from DAC to word lines
    rows = [y + 462, y + 512, y + 562]
    cols = [x + 300, x + 420, x + 540]
    draw.line([(x + 180, y + 320), (x + 180, rows[-1])], fill=CONV, width=4)
    for row_y in rows:
        draw.line([(x + 171, row_y), (x + 610, row_y)], fill=CONV, width=4)
        arrow_head(draw, (x + 300, row_y), (x + 620, row_y), CONV, head=12)
    text(draw, (x + 52, y + 457), "V_i", 22, CONV, bold=True)
    text(draw, (x + 52, y + 497), "逐行驱动", 19, CONV)

    # columns and cross-point devices
    for col_x in cols:
        draw.line([(col_x, y + 445), (col_x, y + 580)], fill=INK, width=4)
        for row_y in rows:
            draw.rounded_rectangle((col_x - 14, row_y - 12, col_x + 14, row_y + 12),
                                   radius=5, fill="#F1CDA0", outline=NOISE, width=2)
    text(draw, (x + 399, y + 431), "每个交点 = 一个电导 G_ij", 19, INK)

    # Ohm + KCL annotation
    text(draw, (x + 123, y + 594), "欧姆定律乘：I_ij = V_i · G_ij", 19, INK)
    text(draw, (x + 123, y + 620), "KCL 列求和：I_j = Σ_i I_ij", 19, INK)

    # column currents -> shared collector -> ADC
    collector_y = y + 579
    draw.line([(x + 100, collector_y), (x + 540, collector_y)], fill=CONV, width=4)
    arrow(draw, [(x + 100, collector_y), (x + 100, y + 650)], CONV, width=4, head=14)

    round_rect(draw, (x + 50, y + 652, x + 340, y + 704), radius=12,
               fill=CONV_FILL, outline=CONV, width=4)
    text(draw, (x + 66, y + 661), "ADC · b_out｜列电流量化", 22, CONV, bold=True)
    arrow(draw, [(x + 342, y + 678), (x + 440, y + 678)], CONV, width=4, head=15)
    round_rect(draw, (x + 443, y + 652, x + 690, y + 704), radius=12,
               fill=BLUE_FILL, outline=BLUE, width=2)
    text(draw, (x + 566, y + 664), "数字校正 · 激活 · 输出", 22, INK, anchor="ma")

    verdict(draw, x + 30, y + 724, "F3 的判定记录", [
        "• 阵列状态 / 列读出 / 阵列内逻辑直接参与乘或加",
        "• 仍要付：DAC/ADC、量化校正、写入/刷新、外围与 I/O",
        "• 存储参与运算 ≠ 零数据搬运；F3 也不自动过收益门。",
    ], ACT)


def main():
    img = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # ---- title -----------------------------------------------------------
    text(draw, (72, 33), "POST-VON NEUMANN  /  PN-F1", 23, BLUE, bold=True)
    text(draw, (68, 63), "融合层级不由距离决定，而由运算发生在哪里决定", 57, INK, bold=True)
    text(draw, (72, 143), "三类数据流 · 两道准入 · 一本闭合账 —— 示意图不按物理比例绘制", 27, MUTED)
    draw_legend(draw)

    # ---- three dataflow panels -----------------------------------------
    y0 = 205
    draw_panel_nmc(draw, 70, y0)
    draw_panel_pim(draw, 830, y0)
    draw_panel_cim(draw, 1590, y0)

    # ---- two gates ------------------------------------------------------
    round_rect(draw, (70, 1135, 1190, 1367), radius=22, fill=PANEL, outline=BORDER, width=2)
    draw.rounded_rectangle((70, 1158, 78, 1344), radius=4, fill=ACT)
    text(draw, (105, 1152), "结构门 G_S ｜先问：哪段算术换了地方？", 33, INK, bold=True)
    for i, line in enumerate([
        "过门：至少一个主导 MAC 阶段由存储侧计算域执行，并消去主机可见的整次往返。",
        "记录：原语 p · 被消去的边界 · 新计算域 · 仍保留的边界。",
        "HBM、大 SRAM、先进封装不自动过门；MAC 仍由原算术单元完成，就是 F0 优化。",
    ]):
        text(draw, (105, 1210 + i * 43), line, 23, INK if i < 2 else MOVE, bold=(i == 2))

    round_rect(draw, (1210, 1135, 2330, 1367), radius=22, fill=PANEL, outline=BORDER, width=2)
    draw.rounded_rectangle((1210, 1158, 1218, 1344), radius=4, fill=CONV)
    text(draw, (1245, 1152), "收益门 G_B ｜再问：把新代价算进去，还赢吗？", 33, INK, bold=True)
    for i, line in enumerate([
        "同输入、同权重、同质量约束，按同一系统边界把算术、搬运、转换、写入、刷新、控制、摊销全入账。",
        "硬约束不恶化，声明的主目标严格改善；只赢一个维度就写帕累托权衡，不写笼统更优。",
        "F3 = CIM 不自动过门；F1 = NMC 也可能在自己的层级过两门。",
    ]):
        text(draw, (1245, 1210 + i * 43), line, 23, INK if i < 2 else CONV, bold=(i == 2))

    # ---- closed ledger strip -------------------------------------------
    round_rect(draw, (70, 1384, 2330, 1524), radius=22, fill=DARK, outline=DARK, width=2)
    text(draw, (100, 1395), "闭合账本 · 一个转换预算 · 一个融合向量", 24, "#A9DAD7", bold=True)
    text(draw, (100, 1433),
         "E_sys = E_act + E_mov + E_cnv + E_wr + E_oh + E_setup / R",
         31, "#F7F4EC")
    text(draw, (100, 1481),
         "Φ(W) = ( f_F0 , f_F1 , f_F2 , f_F3 )", 29, "#A9DAD7")
    text(draw, (1200, 1481),
         "χ_cnv = E_cnv / [ E_B − ( E_C − E_cnv ) ] < 1", 29, "#E8C4F5")
    text(draw, (2110, 1478), "才严格占优", 25, "#F7F4EC")

    # ---- footer ----------------------------------------------------------
    text(draw, (72, 1546),
         "PN-F1 · 工作图 v0.1 · 2026-12-19 · F 级是数据流的工作定义，不是业界术语的唯一裁定，也不是纯度排名。",
         21, MUTED)
    text(draw, (2328, 1546), "01-形式模型 §2–§5", 21, MUTED, anchor="ra")

    img.save(OUTPUT, format="PNG", optimize=True)
    print(f"wrote {OUTPUT} ({img.width} x {img.height})")


if __name__ == "__main__":
    main()
