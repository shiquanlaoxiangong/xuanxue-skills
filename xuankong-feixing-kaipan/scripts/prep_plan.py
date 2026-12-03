#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把手机拍/截的量房图整理成可叠加的底图。

做三件事（都不改变图的几何比例）：
  1. 旋转到文字可读的方向（量房图常被导出成 180° 倒的）
  2. 只保留深色线条与红笔：水印是浅灰斜线，阈值一卡就掉
  3. 剔孤立噪点、留白边，免得墙体贴边被裁

用法：
    python prep_plan.py 原图.png 输出.png --rot 180
    python prep_plan.py 原图.png 输出.png --rot 180 --crop 40,45,762,650
输出后打印外墙框的归一化坐标，直接喂给 kaipan.py --rect
"""
import argparse
import sys

# Pillow / numpy 只在「整理底图」这一步需要；本技能其余功能是纯标准库。
# 放在这里惰性导入，缺依赖时给一句能照做的话，而不是甩一屏 traceback。
try:
    import numpy as np
    from PIL import Image
except ImportError as _e:  # pragma: no cover
    np = None
    Image = None
    _MISSING = _e
else:
    _MISSING = None

INK = 210      # 灰度低于此值才算图上线条（墙体 145~198，水印 225~245）
RED_MIN = 40   # 红色通道要比绿蓝高出这么多才认成红笔


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--rot", type=int, default=0, choices=[0, 90, 180, 270])
    ap.add_argument("--crop", help="x0,y0,x1,y1，原始像素")
    ap.add_argument("--pad", type=int, default=14)
    ap.add_argument("--scale", type=float, default=1,
                    help="放大倍数（线条图放大不糊，手机上双指放大也清楚；默认 1）")
    ap.add_argument("--keep-color", action="store_true",
                    help="保留原图彩色（默认压成墨色线条＋红笔两色）")
    a = ap.parse_args(argv)

    if _MISSING is not None:
        print("这一步需要 Pillow 与 numpy，当前环境缺：%s" % _MISSING.name, file=sys.stderr)
        print("装法： pip install pillow numpy", file=sys.stderr)
        print("不想装也可以：跳过整理，直接把原图交给 kaipan.py 的 --img，"
              "进去后手动框外墙（框四角即可，不影响排盘）。", file=sys.stderr)
        return 2

    im = Image.open(a.src).convert("RGB")
    if a.crop:
        im = im.crop(tuple(int(v) for v in a.crop.split(",")))
    if a.rot:
        im = im.rotate(a.rot, expand=True)

    arr = np.array(im).astype(int)
    R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    g = arr.mean(2)
    red = (R > 130) & (R - G > RED_MIN) & (R - B > RED_MIN)
    ink = (g < INK) & ~red

    # 孤立点（8 邻域没有同伴）当噪点删掉：水印被打散后剩下的碎屑就是这些
    nb = np.zeros(ink.shape, dtype=int)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx == 0 and dy == 0:
                continue
            sh = np.zeros_like(ink)
            ys = slice(max(0, dy), ink.shape[0] + min(0, dy))
            xs = slice(max(0, dx), ink.shape[1] + min(0, dx))
            yd = slice(max(0, -dy), ink.shape[0] + min(0, -dy))
            xd = slice(max(0, -dx), ink.shape[1] + min(0, -dx))
            sh[ys, xs] = ink[yd, xd]
            nb += sh
    ink &= nb >= 2

    if a.keep_color:
        out = arr.astype("uint8").copy()
        out[ink] = out[ink]
        out[g >= INK] = [255, 255, 255]
    else:
        out = np.full(arr.shape, 255, dtype="uint8")
        out[ink] = [45, 42, 38]
        out[red] = [190, 45, 30]

    img = Image.fromarray(out)
    if a.pad:
        canvas = Image.new("RGB", (img.width + a.pad * 2, img.height + a.pad * 2), "white")
        canvas.paste(img, (a.pad, a.pad))
        img = canvas
    if a.scale and abs(a.scale - 1) > 1e-6:
        img = img.resize((int(img.width * a.scale), int(img.height * a.scale)),
                         Image.NEAREST)
    img.save(a.dst)

    # 外墙框：靠「长横/长竖」找，水印是斜线不会被认成墙
    m = np.array(img.convert("L")) < 250
    m = (np.array(img).astype(int).mean(2) < INK)
    H, W = m.shape
    xs, ys = [], []

    def runs(v):
        out_, s = [], None
        for i, b in enumerate(v):
            if b and s is None:
                s = i
            elif not b and s is not None:
                out_.append((s, i))
                s = None
        if s is not None:
            out_.append((s, len(v)))
        return out_

    for y in range(H):
        for s, e in runs(m[y]):
            if e - s >= 60:
                ys.append(y)
    for x in range(W):
        for s, e in runs(m[:, x]):
            if e - s >= 60:
                xs.append(x)
    if xs and ys:
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        print("图像 %dx%d" % (W, H))
        print("外墙框像素：x %d..%d  y %d..%d" % (x0, x1, y0, y1))
        print("--rect %.4f,%.4f,%.4f,%.4f" % (
            x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H))
    print("已保存：%s" % a.dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
