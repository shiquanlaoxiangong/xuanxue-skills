# -*- coding: utf-8 -*-
"""生成市场封面图（16:9 主图 + 1:1 方图）。

配色与 release/icon-512.png 完全一致（同一套：#14161A 底、#FAFAF5 墨、
木#2E7D5B 火#C0392B 土#C9A227 金#D8D8D8 水#1F3A5F），色环沿顺时针
按相生次序 木→火→土→金→水 排布，与头像同构。

用法：python scripts/gen_cover.py
产出：release/cover-1200x675.png、release/cover-1200x1200.png
"""

import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "release")

BG      = (0x14, 0x16, 0x1A)
INK     = (0xFA, 0xFA, 0xF5)
GREY1   = (0xB9, 0xBE, 0xC6)
GREY2   = (0x8A, 0x90, 0x98)
GREY3   = (0x5E, 0x64, 0x6C)
RULE    = (0x2C, 0x30, 0x36)

WX = [(0x2E, 0x7D, 0x5B),   # 木
      (0xC0, 0x39, 0x2B),   # 火
      (0xC9, 0xA2, 0x27),   # 土
      (0xD8, 0xD8, 0xD8),   # 金
      (0x1F, 0x3A, 0x5F)]   # 水

F_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
F_REG  = r"C:\Windows\Fonts\msyh.ttc"

TITLE = "汉字五行属性查询"
SUB   = "6763 个常用字 · 康熙笔画＋五行反查"
POINTS = ["说清每套规矩怎么算", "指出每套规矩在哪失效", "多派冲突时怎么裁决"]
META  = "石泉老闲公  ｜  WorkBuddy 技能"


def f(size, bold=True):
    return ImageFont.truetype(F_BOLD if bold else F_REG, size)


def draw_ring(d, cx, cy, r, width, squash=1.0):
    """五段色环，顺时针 木→火→土→金→水，每段 60°，间隔 12°。"""
    for i, col in enumerate(WX):
        a0 = -90 + i * 72 + 6
        box = [cx - r, cy - r * squash, cx + r, cy + r * squash]
        d.arc(box, a0, a0 + 60, fill=col, width=width)
    d.ellipse([cx - r, cy - r * squash, cx + r, cy + r * squash],
              outline=None)


def center_text(d, cx, y, text, font, fill):
    d.text((cx, y), text, font=font, fill=fill, anchor="ma")
    return d.textbbox((cx, y), text, font=font, anchor="ma")[2] - \
        d.textbbox((cx, y), text, font=font, anchor="ma")[0]


def track_text(d, x, y, text, font, fill, track=6):
    """带字距的小字（用于标签行）。"""
    cur = x
    for ch in text:
        d.text((cur, y), ch, font=font, fill=fill)
        cur += d.textbbox((0, 0), ch, font=font)[2] + track
    return cur - track


def grid(img, step=60):
    d = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    for x in range(0, w, step):
        d.line([(x, 0), (x, h)], fill=(255, 255, 255, 6))
    for y in range(0, h, step):
        d.line([(0, y), (w, y)], fill=(255, 255, 255, 6))


def emblem(img, cx, cy, r, stroke, char_size):
    """色环 + 「五」字，头像同构。"""
    d = ImageDraw.Draw(img)
    draw_ring(d, cx, cy, r, stroke)
    ft = f(char_size)
    # anchor="mm" 按字形包围盒居中；CJK 视觉重心略高，向下微调 1.5%
    d.text((cx, cy + char_size * 0.015), "五", font=ft, fill=INK, anchor="mm")


# ---------------- 16:9 主封面 ----------------
def cover_wide(path):
    W, H = 1200, 675
    img = Image.new("RGB", (W, H), BG)
    grid(img)
    d = ImageDraw.Draw(img)

    # 左：徽标
    emblem(img, 250, 337, 128, 14, 150)

    # 竖分隔线
    d.line([(470, 150), (470, 525)], fill=RULE, width=2)

    x = 540
    track_text(d, x, 178, "WORKBUDDY 技能", f(20, False), GREY3, track=5)

    d.text((x - 2, 214), TITLE, font=f(74), fill=INK)

    d.text((x, 320), SUB, font=f(27, False), fill=GREY1)

    d.line([(x, 380), (x + 560, 380)], fill=RULE, width=2)

    y = 408
    for i, p in enumerate(POINTS):
        d.ellipse([x + 2, y + 11, x + 10, y + 19], fill=WX[i])
        d.text((x + 26, y), p, font=f(24, False), fill=GREY2)
        y += 44

    d.text((x, 560), META, font=f(21, False), fill=GREY3)

    img.save(path, optimize=True)
    return path


# ---------------- 1:1 方图 ----------------
def cover_square(path):
    W = H = 1200
    img = Image.new("RGB", (W, H), BG)
    grid(img)
    d = ImageDraw.Draw(img)

    emblem(img, W // 2, 372, 158, 16, 186)

    center_text(d, W // 2, 596, TITLE, f(82), INK)
    center_text(d, W // 2, 712, SUB, f(28, False), GREY1)

    d.line([(340, 790), (860, 790)], fill=RULE, width=2)

    y = 826
    for i, p in enumerate(POINTS):
        center_text(d, W // 2, y, p, f(25, False), GREY2)
        y += 46

    center_text(d, W // 2, 1052, META, f(22, False), GREY3)

    img.save(path, optimize=True)
    return path


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (cover_wide(os.path.join(OUT, "cover-1200x675.png")),
               cover_square(os.path.join(OUT, "cover-1200x1200.png"))):
        sz = os.path.getsize(fn)
        with Image.open(fn) as im:
            print(f"{os.path.basename(fn)}  {im.size[0]}x{im.size[1]}  {sz/1024:.1f} KB")
