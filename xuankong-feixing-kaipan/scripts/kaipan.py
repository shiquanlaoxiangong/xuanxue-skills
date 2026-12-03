#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""玄空飞星开盘生成器。

把 app_template.html + xk_engine.js + app.js 组装成一个**单文件** HTML。
单文件是硬要求：用户会把文件拷到手机上用，任何外链（CDN、字体、JS）
在离线或弱网下都会让页面变成白板。

用法：
    python kaipan.py                          # 出到当前目录 玄空飞星开盘.html
    python kaipan.py --out 我家.html
    python kaipan.py --du 195 --yun 8 --year 2026 --out 我家.html   # 预置盘面

    # 预置户型图（交付某个宅子时最常用）：
    #   1) 先把量房图整理成底图，会打印外墙框坐标
    #      python prep_plan.py 原图.png 底图.png --rot 180 --crop 40,45,762,650
    #   2) 再生成，打开就是「自家图＋盘」，不用让用户自己传图
    python kaipan.py --du 70 --yun 9 --up-dir 250 \\
        --img 底图.png --rect 0.0928,0.0298,0.7560,0.9137 --out 我家.html
"""
import argparse
import base64
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xuankong as X  # noqa: E402


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def data_url(path):
    """把图片读成 data URL 内联。单文件要求：手机上打开不能有外链。"""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp", "gif": "image/gif", "svg": "image/svg+xml"}
    if ext not in mime:
        raise SystemExit("不支持的图片格式：%s（用 png/jpg/webp）" % ext)
    with open(path, "rb") as f:
        b = base64.b64encode(f.read()).decode("ascii")
    return "data:%s;base64,%s" % (mime[ext], b)


def build(out_path, du=None, zuo=None, yun=None, year=None, up_dir=0, demo=False,
          img=None, rect=None, img_rot=0, opac=None, pan_fade=None,
          ti_mode=None, build_year=None, decl=None, measure=None):
    tpl = read(os.path.join(HERE, "app_template.html"))
    engine = read(os.path.join(HERE, "xk_engine.js"))
    app = read(os.path.join(HERE, "app.js"))

    for name, src in (("engine", engine), ("app", app)):
        if "</script" in src.lower():
            raise SystemExit("%s 含 </script>，内联会截断页面" % name)

    # 初值：--zuo 换算成向首度数（向 = 坐 + 180）
    init = {}
    if zuo:
        init["duXiang"] = (X.SHAN_CENTER[zuo] + 180) % 360
    if du is not None:
        init["duXiang"] = du % 360
    # 磁偏角：--decl 给当地偏角，页面把 --du 当磁北读数、自己折真北（见 references/09）。
    # 只存参数，不在这里换算——否则用户在页面上拖一下滑块，折算就丢了。
    if decl is not None:
        if du is None:
            raise SystemExit("--decl 要与 --du 一起用：--zuo 给的是山名，已是绝对方位，无从折算")
        init["decl"] = decl
    if yun:
        init["buildYun"] = yun
    if year:
        init["year"] = year
    init["buildYear"] = build_year or (X.YUN_START[yun or 9] + 10)
    init["upDir"] = up_dir % 360
    if ti_mode:
        init["tiMode"] = ti_mode
    if measure:
        init["measure"] = measure
    if demo:
        init["demo"] = True
    if img:
        init["img"] = data_url(img)
        if img_rot:
            init["imgRot"] = img_rot
        if opac is not None:
            init["opac"] = opac
        if pan_fade is not None:
            init["panFade"] = pan_fade
    if rect:
        v = [float(t) for t in rect.replace(" ", "").split(",")]
        if len(v) != 4:
            raise SystemExit("--rect 要四个数：x,y,w,h（0~1 的归一化坐标）")
        init["rect"] = {"x": v[0], "y": v[1], "w": v[2], "h": v[3]}

    init_js = "<script>window.__INIT__=%s;</script>\n" % json.dumps(
        init, ensure_ascii=False)

    html = tpl.replace("/*__ENGINE__*/", engine).replace("/*__APP__*/", app)
    html = html.replace("<script>\n", init_js + "<script>\n", 1)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    return out_path, len(html.encode("utf-8"))  # 按字节算，中文三字节，避免把字符数当体积


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成单文件玄空飞星开盘")
    ap.add_argument("--du", type=float, help="向首度数（打开即定位到此盘）")
    ap.add_argument("--zuo", help="坐山（二十四山之一，可与 --du 二选一）")
    ap.add_argument("--yun", type=int, choices=range(1, 10), help="立极元运")
    ap.add_argument("--year", type=int, help="流年")
    ap.add_argument("--up-dir", type=float, default=0,
                    help="结构图上方对应的方位角（0=北，可填任意度数，如 250）")
    ap.add_argument("--demo", action="store_true",
                    help="打开即载入内置示例户型，用于演示叠加效果")
    ap.add_argument("--img", help="把这张户型图内联进页面，打开即可见（png/jpg）")
    ap.add_argument("--rect",
                    help="外墙在图上的归一化位置 x,y,w,h（prep_plan.py 会打印）")
    ap.add_argument("--img-rot", type=int, default=0, help="底图预置旋转角度")
    ap.add_argument("--opac", type=float, help="底图不透明度 0~1")
    ap.add_argument("--pan-fade", type=float,
                    help="排盘浓淡 0~1（有底图时默认 0.62，越小排盘越淡）")
    ap.add_argument("--ti-mode", choices=["loose", "strict", "xiagua", "tigua"],
                    help="替卦判定：loose ±4.5°／strict ±3°／xiagua 强制下卦／tigua 强制替卦")
    ap.add_argument("--build-year", type=int, help="建成（首次入住）年份，地运入囚按它起算")
    ap.add_argument("--decl", type=float,
                    help="当地磁偏角（度，东偏为正、西偏为负）。给出时 --du 视为磁北读数，"
                         "先折算真北再排盘，并在格局细目留一条记录；不给则不折算（磁北口径）")
    ap.add_argument("--measure", choices=["compass", "phone", "unknown"],
                    help="向首度数的来源：compass 罗盘／phone 手机指南针／unknown 未测估算。"
                         "预置进页面，报告与说明栏据此提示这个度数能不能用来判替卦")
    ap.add_argument("--out", default="玄空飞星开盘.html")
    a = ap.parse_args(argv)

    if a.zuo and a.zuo not in X.SHAN:
        raise SystemExit("坐山必须是二十四山之一：%s" % "".join(X.SHAN))

    p, n = build(a.out, a.du, a.zuo, a.yun, a.year, a.up_dir, a.demo,
                 a.img, a.rect, a.img_rot, a.opac, a.pan_fade,
                 a.ti_mode, a.build_year, a.decl, a.measure)
    print("已生成：%s" % os.path.abspath(p))
    print("大小：%.1f KB（单文件，可离线/手机打开）" % (n / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
