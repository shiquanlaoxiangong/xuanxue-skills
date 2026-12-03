#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星 · 盘面与布局图示生成器（输出自包含 HTML）

配套技能：`xuankong-feixing-kaipan`
依赖：同目录 `xuankong.py`（排盘引擎）

用法：
    python pan_tu.py --zuo 子 --yun 9 --year 2026 --out pan.html
    python pan_tu.py --du 195 --yun 8 --year 2026 --month 6
    python pan_tu.py --demo              # 生成一份九运示例

生成内容：
  ① 宅命盘九宫图（运星 / 山星 / 向星 + 旺衰着色）
  ② 流年紫白盘 + 五黄落宫
  ③ 八方位布局图（功能建议 + 宜实宜空 + 忌）
  ④ 逐宫解读表
  ⑤ 本年动工与用事宜忌

所有配色为浅色纸面，适合屏幕阅读与打印。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

import xuankong as X

# ------------------------------------------------------------ 配色
C = {
    "paper": "#f7f3ea",
    "ink": "#2a2724",
    "sub": "#6b6459",
    "line": "#cfc6b4",
    "gold": "#a8842c",
    "red": "#b03a2e",
    "green": "#4a6b47",
    "blue": "#2e5a7a",
    "grey": "#8d8579",
}

WS_COLOR = {
    "旺": "#b0301f",
    "生": "#b9770e",
    "退": "#7d8a76",
    "衰": "#8d8579",
    "死": "#4a5568",
    "煞": "#2f3640",
}
WS_BG = {
    "旺": "#fbeee9",
    "生": "#fdf6e6",
    "退": "#f4f4ef",
    "衰": "#f2f2ed",
    "死": "#eef0f2",
    "煞": "#e9ebee",
}

# ------------------------------------------------------------ 布局规则
# 凶格组合（不分山向，无序判定）
BAD_COMBO = {
    frozenset((2, 5)): ("二五交加", "病符会五黄，古称「二五交加必损主」。忌卧室、忌厨房、忌动土修造；"
                                 "宜作储物、卫浴等压凶之处，或长年安静不用。"),
    frozenset((5, 9)): ("紫黄毒药", "九紫火生五黄土，火土燥烈。忌久坐、忌卧室；"
                                 "宜静，可置金属器（铜）泄土。"),
    frozenset((3, 7)): ("三七斗牛", "金木相战，主口舌、官非、争斗，重则伤损。忌卧室、忌主通道；"
                                 "宜作储物或减少活动。"),
    frozenset((6, 7)): ("六七交剑", "两金相击，主口舌、金属之伤、呼吸系统。忌卧室与厨房相邻。"),
    frozenset((7, 9)): ("七九回禄", "火克金，主火险、肺与口舌。忌堆放易燃物、忌厨房。"),
    frozenset((2, 3)): ("二三斗牛", "木克土，婆媳不和、家人争执、肠胃病。忌主卧。"),
    frozenset((5, 5)): ("双五黄", "五黄重叠，大凶。此宫宜空、宜静，全年不动作最佳。"),
    frozenset((2, 2)): ("双二黑", "病符重叠，纯阴。忌主卧、忌产妇房。"),
    frozenset((5, 7)): ("五七", "土生金而金泄土，主毒疮、意外。忌动土。"),
}

GOOD_COMBO = {
    frozenset((1, 6)): ("一六共宗", "金水相生，主贵人、决断、文书与权柄。宜书房、决策之位。"),
    frozenset((1, 4)): ("一四同宫", "水生木，第一文昌。主考试、文名、创作。宜书房、子女房。"),
    frozenset((4, 9)): ("四九为友", "木生火，主文明、名气、文艺。宜书房、会客。"),
    frozenset((6, 8)): ("六八相生", "土生金，主富贵、置业、稳重。宜客厅、主卧。"),
    frozenset((8, 9)): ("八九婚喜", "火生土，紫白相会。主婚喜、添丁、喜庆。宜婚房、客厅。"),
    frozenset((1, 9)): ("一九合十", "水火既济，主名声、缘分、文书喜庆并见。"),
    frozenset((2, 8)): ("二八合十", "土土比和，主置业安稳，亦须防病符与财土过重。"),
}

FUNC_GOOD = {
    1: ("书房·子女房", "一白主智主贵，宜通宜动，作书房与走道最合。"),
    2: ("仓储·稳实", "二黑当令主田宅厚实，宜作仓储。"),
    3: ("工作室·发展", "三碧当令主生发，宜作需要推进、开张的空间。"),
    4: ("书房·子女房", "四绿为文昌，宜读书写作，忌作厨卫。"),
    5: ("空置·通达", "五黄当令为皇极，宜空旷通达，不作久居。"),
    6: ("书房·会客", "六白主权威决断，宜作书房、会客或长辈居。"),
    7: ("洽谈·演说", "七赤当令主口舌为用，宜作洽谈、演说之所。"),
    8: ("客厅·主卧", "八白为财星，宜作客厅、主卧、收财之位。"),
    9: ("客厅·婚房", "九紫主喜庆姻缘，宜作客厅、婚房，忌作厨卫。"),
}

FUNC_BAD = {
    1: ("过道·储物", "一白退死，智气不显，作过道储物即可。"),
    2: ("卫浴·储物", "二黑为病符，宜压不宜坐卧，作卫浴储物最当。"),
    3: ("储物·少用", "三碧主是非争执，宜静，忌作主卧与主通道。"),
    4: ("书房（文昌）", "四绿虽退，文昌之性仍在，仍可作书房，只是名不显。"),
    5: ("空置·极静", "五黄为戊己大煞，宜静宜空，全年不动为上。"),
    6: ("储物·次要", "六白退死，权威之气已过，不必占旺位。"),
    7: ("卫浴·储物", "七赤主口舌破财，宜压不宜旺，作卫浴储物为宜。"),
    8: ("储物·次要", "八白退气，财气已过，不必占旺位。"),
    9: ("储物·次要", "九紫退气，喜庆已过，不必占旺位。"),
}

WS_RANK = {"旺": 4, "生": 3, "退": 2, "衰": 1, "死": 0, "煞": -1}


def combo_of(a, b):
    """两星同宫的吉凶组合。返回 (吉/凶/平, 格名, 说明)。"""
    key = frozenset((a, b))
    if key in BAD_COMBO:
        name, desc = BAD_COMBO[key]
        return "凶", name, desc
    if key in GOOD_COMBO:
        name, desc = GOOD_COMBO[key]
        return "吉", name, desc
    if 5 in key and key != frozenset((5, 5)):
        other = [x for x in key if x != 5][0]
        return "凶", "五黄会%d%s" % (other, X.STAR_COLOR[other]), \
               "五黄与 %d%s 同宫，土%s之气加重，宜静宜空，忌动土与久坐。" % (
                   other, X.STAR_COLOR[other], X.STAR_WX[other])
    return "平", "", ""


def advise(cell, yun):
    """给单宫出布局建议。返回 dict。"""
    shan, xiang, yun_star, gong = cell["shan"], cell["xiang"], cell["yun"], cell["gong"]
    ws_s, why_s = X.wang_shuai(shan, yun)
    ws_x, why_x = X.wang_shuai(xiang, yun)
    kind, cname, cdesc = combo_of(shan, xiang)

    # 中宫单列：不作格局论
    if gong == "中":
        return {
            "level": "中", "combo": "",
            "main": "宅心·动线",
            "sub": "",
            "avoid": ["重物堆压", "大型柜体", "厕所压中宫"],
            "reasons": ["中宫为宅心，宜通不宜塞；山星 %d（%s）、向星 %d（%s）落此，"
                        "只作静态参考，不当格局之主。" % (shan, ws_s, xiang, ws_x)],
            "shi_kong": "通",
            "ws_s": ws_s, "ws_x": ws_x,
        }

    reasons = []
    main = sub = ""
    avoid = []
    shi_kong = "静"

    # ① 组合凶 —— 压凶优先，盖过一切
    if kind == "凶":
        main = FUNC_BAD[5][0] if 5 in (shan, xiang) else "卫浴·储物"
        sub = ""
        avoid = ["卧室", "厨房", "动土", "久坐久卧"]
        reasons.append("【%s】%s" % (cname, cdesc))
        shi_kong = "静"
    else:
        # ② 按旺衰排序，旺者定主功能
        cand = sorted(
            [("山", shan, ws_s, why_s), ("向", xiang, ws_x, why_x)],
            key=lambda t: WS_RANK[t[2]], reverse=True)
        who, star, ws, why = cand[0]
        table = FUNC_GOOD if WS_RANK[ws] >= 3 else FUNC_BAD
        main = table[star][0]
        reasons.append("%s星 %d 为%s（%s）：%s" % (who, star, ws, why, table[star][1]))
        if WS_RANK[ws] >= 3:
            shi_kong = "实" if who == "山" else "空"

        who2, star2, ws2, why2 = cand[1]
        if WS_RANK[ws2] >= 3 and WS_RANK[ws] >= 3:
            t2 = FUNC_GOOD
            sub = t2[star2][0]
            # 山向两旺同宫：既要实（聚丁）又要空（收水），外局须「水外有山」
            shi_kong = "实空兼备"
            reasons.append("%s星 %d 亦为%s，可与主功能并用；此宫宜「水外有山」，"
                           "先空后实，方可丁财两得。" % (who2, star2, ws2))
        elif WS_RANK[ws2] <= 0:
            sub = FUNC_BAD[star2][0]
            reasons.append("%s星 %d 为%s，此宫另一半宜作%s。" % (
                who2, star2, ws2, FUNC_BAD[star2][0]))
        else:
            sub = FUNC_BAD[star2][0]
            reasons.append("%s星 %d 为%s：%s" % (who2, star2, ws2, FUNC_BAD[star2][1]))

        if kind == "吉":
            reasons.insert(0, "【%s】%s" % (cname, cdesc))

    if 5 in (shan, xiang):
        avoid += ["钻孔敲打"]
    if 2 in (shan, xiang):
        avoid += ["孕妇病人"]

    if sub == main:            # 两星同断时不再重复
        sub = ""

    def uniq(seq):
        out = []
        for x in seq:
            if x not in out:
                out.append(x)
        return out

    return {
        "level": kind, "combo": cname,
        "main": main, "sub": sub,
        "avoid": uniq(avoid),
        "reasons": uniq(reasons),
        "shi_kong": shi_kong,
        "ws_s": ws_s, "ws_x": ws_x,
    }


# ------------------------------------------------------------ SVG 片段
YEAR_LVL_COLOR = {
    "催旺": "#3e7a3a",
    "暂解": "#4a6b47",
    "反制": "#6b7a63",
    "无碍": "#8a7a5c",
    "受制": "#b0603a",
    "耗": "#a06a3a",
    "加重": "#b03a2e",
    "中平": "#8c8375",
}


def year_cell(cell, shens, yun, g):
    """逐宫表里的「本年」单元格：流年星 + 主客生克档。只看原局山向两星各受何影响。"""
    ys = shens["year_pan"][str(g)]
    if ys == 5:
        return ("<b style='color:#b03a2e'>%d 黄</b><br>"
                "<span style='font-size:11px'>按煞论·忌动土</span>" % ys)
    rows = []
    for who, star in (("山", cell["shan"]), ("向", cell["xiang"])):
        rel, why, lvl, act = X.liunian_judge(star, ys, yun)
        if lvl in ("中平", "无碍"):
            continue
        rows.append("<span style='color:%s'>%s%s</span>"
                    % (YEAR_LVL_COLOR[lvl], who, lvl))
    head = "<b>%d %s</b>" % (ys, X.STAR_COLOR[ys])
    if not rows:
        return head + "<br><span style='font-size:11px;color:#8a7a5c'>无扰</span>"
    return head + "<br>" + "　".join(rows)


def star_style(ws):
    return WS_COLOR.get(ws, C["grey"]), WS_BG.get(ws, "#fff")


def svg_pan(pan, size=176):
    """宅命盘九宫 SVG。每宫：左上山星、右上向星、底部运星、中央宫名方位。"""
    gap = 6
    W = size * 3 + gap * 4
    yun = pan.get("cur_yun", pan["yun"])
    g_zuo, g_xiang = pan["g_zuo"], pan["g_xiang"]

    out = []
    out.append('<svg viewBox="0 0 %d %d" width="100%%" style="max-width:560px;display:block;margin:0 auto">' % (W, W))
    out.append('<rect width="%d" height="%d" fill="%s"/>' % (W, W, "#fffdf8"))

    for r, row in enumerate(X.GRID):
        for c, g in enumerate(row):
            cell = pan["cells"][str(g)]
            ws_s, _ = X.wang_shuai(cell["shan"], yun)
            ws_x, _ = X.wang_shuai(cell["xiang"], yun)
            x = gap + c * (size + gap)
            y = gap + r * (size + gap)

            # 底
            bg = "#fffaf2"
            if g == g_zuo:
                bg = "#f6efe0"
            if g == g_xiang:
                bg = "#eef3f6"
            out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="6" fill="%s" stroke="%s" stroke-width="1.2"/>'
                       % (x, y, size, size, bg, C["line"]))
            if g == g_zuo:
                out.append('<rect x="%d" y="%d" width="%d" height="26" rx="6" fill="%s"/>' % (x, y, size, C["gold"]))
                out.append('<text x="%d" y="%d" font-size="13" fill="#fff" text-anchor="middle">坐　山</text>'
                           % (x + size / 2, y + 18))
            if g == g_xiang:
                out.append('<rect x="%d" y="%d" width="%d" height="26" rx="6" fill="%s"/>' % (x, y, size, C["blue"]))
                out.append('<text x="%d" y="%d" font-size="13" fill="#fff" text-anchor="middle">向　首</text>'
                           % (x + size / 2, y + 18))

            # 山星（左上）
            cs, bs = star_style(ws_s)
            out.append('<text data-cell="%d" data-role="shan" x="%d" y="%d" font-size="38" font-weight="700" fill="%s" text-anchor="middle">%d</text>'
                       % (g, x + 36, y + 62, cs, cell["shan"]))
            out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">山·%s</text>'
                       % (x + 36, y + 78, cs, ws_s))

            # 向星（右上）
            cx, bx = star_style(ws_x)
            out.append('<text data-cell="%d" data-role="xiang" x="%d" y="%d" font-size="38" font-weight="700" fill="%s" text-anchor="middle">%d</text>'
                       % (g, x + size - 36, y + 62, cx, cell["xiang"]))
            out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">向·%s</text>'
                       % (x + size - 36, y + 78, cx, ws_x))

            # 中央宫名
            nm = "中宫" if g == 5 else "%s宫" % cell["gong"]
            dr = "" if g == 5 else cell["dir"]
            out.append('<text x="%d" y="%d" font-size="14" fill="%s" text-anchor="middle" letter-spacing="1">%s</text>'
                       % (x + size / 2, y + size / 2 + 14, C["ink"], nm))
            out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">%s</text>'
                       % (x + size / 2, y + size / 2 + 30, C["sub"], dr))

            # 运星（底部）
            out.append('<text x="%d" y="%d" font-size="10" fill="%s" text-anchor="middle">运</text>'
                       % (x + size / 2 - 8, y + size - 10, C["sub"]))
            out.append('<text data-cell="%d" data-role="yun" x="%d" y="%d" font-size="15" fill="%s" text-anchor="middle" font-weight="600">%d</text>'
                       % (g, x + size / 2 + 7, y + size - 10, C["sub"], cell["yun"]))

    out.append("</svg>")
    return "".join(out)


def svg_layout(pan, advice, year_shens=None):
    """八方位布局图：中宫为宅，八方标注建议功能与宜实宜空。"""
    size = 148
    gap = 8
    pad = 36
    W = size * 3 + gap * 4 + pad * 2
    H = W
    yun = pan.get("cur_yun", pan["yun"])
    out = ['<svg viewBox="0 0 %d %d" width="100%%" style="max-width:560px;display:block;margin:0 auto">' % (W, H)]
    out.append('<rect width="%d" height="%d" fill="#fffdf8"/>' % (W, H))

    # 方位罗盘字
    labels = [("南", W / 2, 22), ("北", W / 2, H - 10),
              ("东", 16, H / 2), ("西", W - 16, H / 2)]

    for r, row in enumerate(X.GRID):
        for c, g in enumerate(row):
            cell = pan["cells"][str(g)]
            ad = advice[g]
            x = pad + c * (size + gap)
            y = pad + r * (size + gap)
            lv = ad["level"]
            stroke = {"凶": "#b03a2e", "吉": "#4a6b47", "中": C["gold"]}.get(lv, C["line"])
            dash = ' stroke-dasharray="4 3"' if lv == "凶" else ""
            out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="8" fill="%s" stroke="%s" stroke-width="1.6"%s/>'
                       % (x, y, size, size, "#fffaf2", stroke, dash))

            if g == 5:
                out.append('<text x="%d" y="%d" font-size="22" fill="%s" text-anchor="middle" font-weight="700">宅</text>'
                           % (x + size / 2, y + size / 2 - 10, C["ink"]))
                out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">中宫 · 宅心</text>'
                           % (x + size / 2, y + size / 2 + 10, C["sub"]))
                out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">坐%s向%s</text>'
                           % (x + size / 2, y + size / 2 + 28, C["sub"], pan["zuo"], pan["xiang"]))
                out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">宜通不宜塞</text>'
                           % (x + size / 2, y + size - 12, C["gold"]))
                continue

            out.append('<text x="%d" y="%d" font-size="12" fill="%s" text-anchor="middle">%s · %s</text>'
                       % (x + size / 2, y + 20, C["sub"], cell["gong"], cell["dir"]))
            out.append('<text x="%d" y="%d" font-size="12" fill="%s" text-anchor="middle">山%d 向%d</text>'
                       % (x + size / 2, y + 38, C["ink"], cell["shan"], cell["xiang"]))

            fy = y + 60
            out.append('<text x="%d" y="%d" font-size="13" fill="%s" text-anchor="middle">%s</text>'
                       % (x + size / 2, fy, C["ink"], html.escape(ad["main"])))
            if ad["sub"]:
                out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">次：%s</text>'
                           % (x + size / 2, fy + 18, C["sub"], html.escape(ad["sub"])))
            out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">宜%s</text>'
                       % (x + size / 2, y + size - 12, C["gold"], ad["shi_kong"]))

            if year_shens and year_shens["year_pan"][str(g)] == 5:
                out.append('<rect x="%d" y="%d" width="52" height="17" rx="8.5" fill="%s"/>'
                           % (x + 8, y + size - 46, C["red"]))
                out.append('<text x="%d" y="%d" font-size="10" fill="#fff" text-anchor="middle">年五黄</text>'
                           % (x + 34, y + size - 34))

    for t, lx, ly in labels:
        out.append('<text x="%d" y="%d" font-size="13" fill="%s" text-anchor="middle">%s</text>'
                   % (lx, ly, C["sub"], t))
    out.append("</svg>")
    return "".join(out)


def svg_year_pan(shens, mstar=None):
    size = 92
    gap = 5
    W = size * 3 + gap * 4
    out = ['<svg viewBox="0 0 %d %d" width="100%%" style="max-width:340px;display:block;margin:0 auto">' % (W, W)]
    out.append('<rect width="%d" height="%d" fill="#fffdf8"/>' % (W, W))
    for r, row in enumerate(X.GRID):
        for c, g in enumerate(row):
            v = shens["year_pan"][str(g)]
            x = gap + c * (size + gap)
            y = gap + r * (size + gap)
            is5 = (v == 5)
            bg = "#f2e6e3" if is5 else "#fffaf2"
            stroke = C["red"] if is5 else C["line"]
            out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="4" fill="%s" stroke="%s" stroke-width="%s"/>'
                       % (x, y, size, size, bg, stroke, "1.6" if is5 else "1"))
            out.append('<text x="%d" y="%d" font-size="9" fill="%s" text-anchor="middle">%s</text>'
                       % (x + size / 2, y + 16, C["sub"], "中宫" if g == 5 else X.GONG_DIR[g]))
            out.append('<text x="%d" y="%d" font-size="26" font-weight="700" fill="%s" text-anchor="middle">%d</text>'
                       % (x + size / 2, y + 46, C["red"] if is5 else C["ink"], v))
            out.append('<text x="%d" y="%d" font-size="9" fill="%s" text-anchor="middle">%s</text>'
                       % (x + size / 2, y + 64, C["sub"], X.STAR_WX[v]))
            if mstar:
                mv = mstar[1][g]
                out.append('<text x="%d" y="%d" font-size="11" fill="%s" text-anchor="middle">月%d</text>'
                           % (x + size / 2, y + size - 8, C["blue"], mv))
    out.append("</svg>")
    return "".join(out)


# ------------------------------------------------------------ HTML
CSS = """
*{box-sizing:border-box}
body{margin:0;background:%(paper)s;color:%(ink)s;
 font-family:-apple-system,"PingFang SC","Microsoft YaHei","Noto Serif SC",serif;
 line-height:1.75;-webkit-font-smoothing:antialiased}
.wrap{max-width:900px;margin:0 auto;padding:28px 18px 64px}
h1{font-size:26px;margin:0 0 4px;letter-spacing:2px;font-weight:700}
h2{font-size:17px;margin:34px 0 12px;padding-left:10px;border-left:4px solid %(gold)s;letter-spacing:1px}
.sub{color:%(sub)s;font-size:13px;letter-spacing:1px}
.card{background:#fffdf8;border:1px solid %(line)s;border-radius:10px;padding:18px;margin:14px 0}
.badge{display:inline-block;padding:3px 12px;border-radius:14px;font-size:13px;margin:4px 6px 4px 0;
 border:1px solid %(line)s;background:#fff}
.badge.k{background:#f6efe0;border-color:%(gold)s;color:#7a5d18;font-weight:600}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
table{width:100%%;border-collapse:collapse;font-size:13px}
th,td{padding:8px 6px;border-bottom:1px solid %(line)s;text-align:left;vertical-align:top}
th{color:%(sub)s;font-weight:600;font-size:12px;letter-spacing:1px}
td.n{font-weight:700;font-size:15px}
.tag{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11px;margin-right:4px}
.t-w{background:#fbeee9;color:#b0301f}
.t-s{background:#fdf6e6;color:#b9770e}
.t-r{background:#f2f2ed;color:#7d8a76}
.t-x{background:#eef0f2;color:#4a5568}
.t-z{background:#e9ebee;color:#2f3640}
.warn{background:#fbf0ee;border-left:3px solid %(red)s;padding:10px 14px;border-radius:0 6px 6px 0;margin:10px 0;font-size:13px}
.note{background:#f4f1e8;border-left:3px solid %(gold)s;padding:10px 14px;border-radius:0 6px 6px 0;margin:10px 0;font-size:13px}
.legend{font-size:12px;color:%(sub)s}
.legend span{margin-right:14px}
@media(max-width:640px){
 .wrap{padding:18px 12px 48px}h1{font-size:21px}
 .grid2{grid-template-columns:1fr}
 table{font-size:12px}th,td{padding:6px 4px}
}
@media print{body{background:#fff}.card{break-inside:avoid}}
""" % C


# ------------------------------------------------------------ 外局实地核验（2026-11 补）
# 格局四型全靠外局兑现，而「向首被堵」在现实里有四张脸，判错一档结论就全反：
#   实墙 2 米内  → 气到即断（气阻）
#   长廊对户门   → 气到而直冲（直巷对门）——最容易被误判成「实墙」，因为远处确实有门/墙
#   对面有开口   → 气有来处而不聚（半成）
#   两端皆通     → 气穿门而过（穿堂）
# 判据只要三个数：走廊净宽、门到尽头纵深、对面是什么。量一次，判一次，别凭照片印象。
WAIJU_OPP = {
    "wall": "实墙（无开口）",
    "door": "他户的入户门",
    "opening": "开口 / 窗 / 通口",
    "mingtang": "空场 / 平台",
    "none": "无遮挡",
}


def waiju_judge(w):
    """返回 (档名, 一句断语, 水兑现, 山兑现)。"""
    d = float(w.get("depth") or 0)
    opp = w.get("opp") or "wall"
    through = str(w.get("through") or "").lower() in ("1", "true", "yes", "y")
    if opp == "wall" and 0 < d < 2.0:
        return ("气阻", "向首两米内即实墙，旺气到门口就断，纳不进来。", "无", "无")
    if through and d >= 3:
        return ("穿堂", "两端皆通，气穿门而过，财来财去。", "有（过路水）", "无")
    if opp == "door":
        return ("直巷对门", "巷道直冲到对户门前：气到得了，停不住。", "有（直冲）", "无")
    if opp == "opening":
        return ("半成", "对面有开口，气有来处，但不成堂。", "有（弱）", "弱")
    if opp == "mingtang":
        return ("明堂", "门前有成片空场，气可停蓄。", "有", "看远处有无楼体")
    return ("走廊夹", "两侧实墙夹气，宽窄定生死。", "有（窄）", "无")


def svg_waiju(w):
    """门口平面示意：门内走道 → 入户门 → 走廊 → 尽头。按统一比例 57.8px/m，走道与走廊不失真。"""
    dw = float(w.get("width") or 1.9)
    dep = float(w.get("depth") or 4.5)
    ins = float(w.get("inside") or 1.05)
    opp = w.get("opp") or "door"
    sub, line = C["sub"], C["line"]
    gold, red = C["gold"], C["red"]

    PX = 57.8                                  # 每米像素
    cw = dw * PX                               # 走廊净宽
    ch = max(150.0, min(300.0, dep * PX))      # 走廊纵深（过长封顶）
    inw = ins * PX                             # 走道净宽
    doorw = 0.9 * PX                           # 门洞
    cx = 320.0
    wallw = 44.0                               # 两侧墙体画出来的厚度（示意）

    top, mid = 52.0, 208.0                     # 走道顶 / 门线
    y_end = mid + ch
    H = int(y_end + 92)
    o = []
    o.append('<svg viewBox="0 0 640 %d" width="100%%" style="max-width:640px;display:block;margin:6px auto" '
             'font-family="-apple-system,PingFang SC,Microsoft YaHei,sans-serif">' % H)
    o.append('<rect width="640" height="%d" fill="#fffdf8"/>' % H)

    # ① 走廊两侧墙，先铺底
    o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="#cdc3ad" stroke="%s"/>'
             % (cx - cw / 2 - wallw, mid, wallw, ch + 26, line))
    o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="#cdc3ad" stroke="%s"/>'
             % (cx + cw / 2, mid, wallw, ch + 26, line))
    # ② 走廊地面
    o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="#fbf8f0" stroke="%s"/>'
             % (cx - cw / 2, mid + 12, cw, ch, line))

    # ③ 室内走道 + 两侧柜
    o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="%.0f" fill="#f1ebdd" stroke="%s"/>'
             % (cx - inw / 2, top, inw, mid - top, line))
    o.append('<rect x="%.0f" y="%.0f" width="72" height="%.0f" fill="#e4d9c0" stroke="%s"/>'
             % (cx - inw / 2 - 72, top, mid - top, line))
    o.append('<rect x="%.0f" y="%.0f" width="72" height="%.0f" fill="#e4d9c0" stroke="%s"/>'
             % (cx + inw / 2, top, mid - top, line))
    o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">柜</text>'
             % (cx - inw / 2 - 36, top + 96, sub))
    o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">鞋柜</text>'
             % (cx + inw / 2 + 36, top + 96, sub))
    o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">门内走道</text>'
             % (cx, top + 30, sub))
    o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">净宽 %.2f m</text>'
             % (cx, top + 48, sub, ins))

    # ④ 门洞两侧墙（黑＝实墙）
    o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="14" fill="#4a443c"/>'
             % (cx - cw / 2 - wallw, mid - 2, cw / 2 + wallw - doorw / 2))
    o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="14" fill="#4a443c"/>'
             % (cx + doorw / 2, mid - 2, cw / 2 + wallw - doorw / 2))
    # ⑤ 门扇：外开，铰链在左，向走廊侧旋出 90°
    o.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="3"/>'
             % (cx - doorw / 2, mid + 12, cx - doorw / 2, mid + 12 + doorw, gold))
    o.append('<path d="M %.0f %.0f A %.0f %.0f 0 0 1 %.0f %.0f" fill="none" stroke="%s" '
             'stroke-width="1" stroke-dasharray="3 3"/>'
             % (cx + doorw / 2, mid + 12, doorw, doorw, cx - doorw / 2, mid + 12 + doorw, gold))

    # ⑥ 尽头
    if opp == "door":
        o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="14" fill="#4a443c"/>'
                 % (cx - cw / 2, y_end + 12, cw))
        o.append('<rect x="%.0f" y="%.0f" width="48" height="12" fill="%s"/>'
                 % (cx - 24, y_end + 1, gold))
        o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">对户门（他户入户门）</text>'
                 % (cx, y_end + 44, red))
    elif opp == "wall":
        o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="16" fill="#4a443c"/>'
                 % (cx - cw / 2, y_end + 12, cw))
        o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">实墙</text>'
                 % (cx, y_end + 46, red))
    elif opp == "opening":
        o.append('<rect x="%.0f" y="%.0f" width="%.0f" height="16" fill="#fbf8f0" stroke="%s"/>'
                 % (cx - cw / 2, y_end + 12, cw, line))
        o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">开口 / 通口</text>'
                 % (cx, y_end + 46, sub))
    else:
        o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">空场</text>'
                 % (cx, y_end + 42, sub))

    # ⑦ 气路箭头：自尽头直冲门口
    o.append('<defs><marker id="aw" markerWidth="9" markerHeight="9" refX="6" refY="3" orient="auto">'
             '<path d="M0,0 L6,3 L0,6 z" fill="%s"/></marker></defs>' % red)
    o.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="1.6" '
             'stroke-dasharray="7 5" marker-end="url(#aw)"/>'
             % (cx, y_end - 28, cx, mid + doorw + 16, red))
    o.append('<text x="%.0f" y="%.0f" font-size="11" fill="%s" text-anchor="start">气直冲</text>'
             % (cx + 9, mid + ch * 0.66, red))

    # ⑧ 尺寸与说明
    o.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="1"/>'
             % (cx + cw / 2, mid + 58, cx + cw / 2 + 9, mid + 58, sub))
    o.append('<text x="%.0f" y="%.0f" font-size="11" fill="%s" text-anchor="start">走廊宽 %.1f m</text>'
             % (cx + cw / 2 + 12, mid + 62, sub, dw))
    o.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s" stroke-width="1"/>'
             % (cx + cw / 2 + wallw + 6, mid, cx + cw / 2 + wallw + 6, y_end + 12, sub))
    o.append('<text x="%.0f" y="%.0f" font-size="11" fill="%s" text-anchor="start">纵深约 %.1f m</text>'
             % (cx + cw / 2 + wallw + 10, mid + ch / 2, sub, dep))
    o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle" font-weight="600">入户门 0.9 m</text>'
             % (cx, mid + doorw + 40, gold))
    o.append('<text x="%.0f" y="%.0f" font-size="12" fill="%s" text-anchor="middle">↓ 图下＝向首 %s（%.0f°），上＝坐山</text>'
             % (cx, y_end + 74, sub, w.get("xiang") or "", float(w.get("du") or 0)))
    o.append('</svg>')
    return "".join(o)


def waiju_block(w, pan=None):
    """外局实录块：判档 + 平面示意 + 对格局兑现度。"""
    name, why, water, mount = waiju_judge(w)
    dw = float(w.get("width") or 0)
    dep = float(w.get("depth") or 0)
    ins = float(w.get("inside") or 0)
    opp = w.get("opp") or "wall"
    rows = [
        ("门内走道", ("净宽 %.2f m" % ins) if ins else "未量"),
        ("门外走廊", ("净宽 %.1f m" % dw) if dw else "未量"),
        ("门到尽头", ("约 %.1f m" % dep) if dep else "未量"),
        ("正对是什么", WAIJU_OPP.get(opp, opp)),
    ]
    b = ["<div class='card'>"]
    b.append("<h2 style='margin-top:0'>外局实地核验</h2>")
    b.append("<div><span class='badge k'>%s</span>" % name)
    for k, v in rows:
        b.append("<span class='badge'>%s %s</span>" % (k, html.escape(str(v))))
    b.append("</div>")
    b.append("<p style='margin:10px 0 4px'><b>%s</b>　%s</p>" % (name, why))
    b.append(svg_waiju(w))
    b.append("<table style='margin-top:8px'><tr><th>双星会向要求</th><th>本宅兑现</th></tr>"
             "<tr><td>向前有水（路、明堂）</td><td class='n'>%s</td></tr>"
             "<tr><td>水外有山（楼体、案山）</td><td class='n'>%s</td></tr></table>"
             % (water, mount))
    if w.get("note"):
        b.append("<div class='note'>%s</div>" % html.escape(w["note"]))
    b.append("<div class='warn'>判档取自现场实测的宽、深、对面三项，<b>取代上方通用的「向首被堵」一句</b>。"
             "同一句「走廊夹」，对面是墙、是门、是通口，差一整档——所以必须量，不能凭印象。</div>")
    b.append("</div>")
    return "".join(b)


def zhaishi_block(s):
    """宅史与运程：建成、转手、入宅、有无大修、换天心之辨。
    二手宅必写 —— 立极运按期入宅的宅取，前户的年份不算本户的账。"""
    t = html.escape(s).replace("\n", "<br>")
    return ("<div class='card'><h2 style='margin-top:0'>宅史与运程</h2>"
            "<p style='margin:0;line-height:1.9'>%s</p></div>" % t)


def parse_waiju(s):
    """解析 --waiju "width=1.9,depth=4.5,opp=door,through=0,inside=1.05,note=…" """
    if not s:
        return None
    w = {}
    for seg in s.split(","):
        if "=" not in seg:
            continue
        k, v = seg.split("=", 1)
        w[k.strip()] = v.strip()
    return w or None


def build_html(pan, shens=None, mstar=None, title=None, build_year=None, waiju=None,
               zhaishi=None, measure=None, ti_mode=None):
    # 测法不许省略：没传就按「未测／估算」写，读报告的人才知道这个度数分量几何。
    measure = measure or "unknown"
    yun = pan["yun"]                      # 立极运：标题、格局、运层归属
    cy = pan.get("cur_yun", yun)          # 当前运：旺衰判定
    advice = {g: advise(pan["cells"][str(g)], cy) for g in range(1, 10)}

    zuo, xiang = pan["zuo"], pan["xiang"]
    pat = pan["pattern"]
    t = title or "%d 运　%s山%s向 · 玄空宅命盘" % (yun, zuo, xiang)

    h = []
    h.append('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">')
    h.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    h.append("<title>%s</title><style>%s</style></head><body><div class='wrap'>" % (html.escape(t), CSS))

    h.append("<h1>%s</h1>" % html.escape(t))
    cy = pan.get("cur_yun", yun)
    # 三层时间必须各自交代清楚（SKILL.md §八）：即使立极运＝当前运也要写明，
    # 否则读者不知道旺衰是按哪一层判的，条件的「运已交脱」提示才不会出现。
    wy = "立极 %s%s运　·　旺衰按当前 %s%s运判" % (
        X.SAN_YUAN[yun], "一二三四五六七八九"[yun - 1],
        X.SAN_YUAN[cy], "一二三四五六七八九"[cy - 1])
    h.append("<div class='sub' data-field='three-tier' data-jidi='%d' data-wangshuai='%d'>"
             "起盘 %s　·　%s　·　%s</div>" % (
                 yun, cy, datetime.now().strftime("%Y-%m-%d"), wy,
                 "兼向·替卦" if pan["jian"] else "下卦·正向"))
    h.append("<div class='sub' data-field='pan-kind' data-pan-ti='%d'>%s</div>"
             % (1 if pan["jian"] else 0,
                "本盘按兼向起替卦，山向入中之数已按替卦诀替换" if pan["jian"]
                else "本盘按下卦起，山向入中仍用运星本数"))
    if build_year:
        h.append("<div class='sub' style='margin-top:2px' data-field='build-year' data-year='%d'>"
                 "建成／首次入住：<b>%d</b> 年"
                 "（地运与入囚从此年起算，不是从起盘日算）</div>" % (build_year, build_year))
    # 测量方式：报告的必要交代。没有这一行，读报告的人无从判断这个度数的分量。
    if measure:
        _M = {"compass": ("罗盘", "±1°，可用于判下卦／替卦"),
              "phone": ("手机指南针", "±5–10°，与 4.5° 兼向阈值同量级；压分界时不要据此定替卦"),
              "unknown": ("未测／估算", "结论只能当示意，不能当实测")}
        _mn, _mw = _M.get(measure, (measure, ""))
        h.append("<div class='sub' style='margin-top:2px' data-field='measure' data-measure='%s'>"
                 "测量方式：<b>%s</b>（%s）</div>"
                 % (html.escape(measure), html.escape(_mn), html.escape(_mw)))
    # 替卦档位同样不许省略：宽 4.5° 与严 3° 在 3°–4.5° 段结论相反。
    _TM = {"loose": ("宽 4.5°", "沈氏通行软件常用"),
           "strict": ("严 3°", "沈氏原口诀口径"),
           "xiagua": ("强制下卦", "两盘对照用"),
           "tigua": ("强制替卦", "两盘对照用")}
    _tn, _td = _TM.get(ti_mode or "loose", (ti_mode or "宽 4.5°", ""))
    h.append("<div class='sub' style='margin-top:2px' data-field='ti-mode' data-ti-mode='%s'"
             " data-pan-ti='%d'>替卦档位：<b>%s</b>（%s）；换档会改盘，不得省略。</div>"
             % (html.escape(ti_mode or "loose"), 1 if pan["jian"] else 0,
                html.escape(_tn), html.escape(_td)))
    if cy != yun:
        h.append("<div class='note' style='margin-top:10px'><b>运已交脱</b>　盘不变——"
                 "运盘、山盘、向盘与格局都由立极之运定死；变的只是各星旺衰："
                 "%d 运旺星到 %d 运已退气，%d 运旺星才是当今。"
                 "下方所有「旺/生/退/衰/死/煞」均按 %d 运判。</div>"
                 % (yun, cy, cy, cy))
    h.append("<div style='margin-top:10px'>")
    h.append("<span class='badge k' data-field='pattern' data-pattern='%s'>%s</span>"
             % (html.escape(pat["key"]), pat["key"]))
    h.append("<span class='badge'>坐 %s（%s元·%s）</span>" % (
        zuo, pan["zuo_yuan"], "阳" if X.yang_of(zuo) else "阴"))
    h.append("<span class='badge'>向 %s（%s元·%s）</span>" % (
        xiang, pan["xiang_yuan"], "阳" if X.yang_of(xiang) else "阴"))
    h.append("<span class='badge'>山星 %d %s飞</span>" % (pan["shan_in"], "顺" if pan["shan_shun"] else "逆"))
    h.append("<span class='badge'>向星 %d %s飞</span>" % (pan["xiang_in"], "顺" if pan["xiang_shun"] else "逆"))
    h.append("</div>")

    # 格局
    # 四格局全靠外局兑现，报告里必须留一句核验，否则只是纸面结论
    _EXT = {
        "双星会向": "向前须「水外有山」：明堂能停气、远处有楼可关。"
                    "向首若被走廊夹、对门或实墙堵，格成而局不就，降为平顺。",
        "双星会坐": "坐后须「山外有水」：后有实靠、再后有水或空地，否则旺丁落空。",
        "旺山旺向": "须坐后实、向前空两者兼备，缺一即空局；前端被走廊夹等同向前堵。",
        "上山下水": "本主损丁破财；若外局为「坐空朝满」（后临水、前见山）反成吉局，须实地核。",
    }
    _ext = _EXT.get(pat["key"])
    h.append("<div class='note'><b>格局｜%s</b><br>%s%s</div>" % (
        pat["key"], pat["desc"],
        ("<br><b>外局核验</b>　" + _ext) if (_ext and not waiju) else ""))
    if waiju:
        h.append(waiju_block(waiju, pan))
    if zhaishi:
        h.append(zhaishi_block(zhaishi))
    if cy != yun:
        ws_p, why_p = X.wang_shuai(yun, cy)
        h.append("<div class='note' style='border-left-color:#b03a2e'><b>格局效力已减</b>　"
                 "此格局所倚的当令星是 %d %s。到 %d 运，它已属「%s」（%s）。"
                 "结构还在、应验的路子还在，但力度按运递减——"
                 "不可再按立极当年的份量去指望。</div>"
                 % (yun, X.STAR_COLOR[yun], cy, ws_p, why_p))
    if pan["ti_note"]:
        h.append("<div class='note'>替卦：%s</div>" % html.escape("；".join(pan["ti_note"])))

    # 格局细目：地运入囚 / 合十 / 城门 / 伏吟反吟 / 三般打劫条件（2026-11 补）
    _ex = X.judge_extra(pan, cy, build_year, (shens or {}).get("year"))
    _f = []
    _dy = _ex["di_yun"]
    if _dy.get("immediate"):
        _f.append("<b>地运·当运即囚</b>　%s。" % _dy["note"])
    elif _dy["years"] is None:
        _f.append("<b>地运</b>　向星 %d 入中，五黄不论囚，不计年限。" % _dy["qiu_yun"])
    else:
        _rq = _ex["ru_qiu"]
        _f.append("<b>地运 %d 年</b>　%d 运入囚%s。%s" % (
            _dy["years"], _dy["qiu_yun"],
            ("（约 %d 年）" % _rq["year"]) if _rq["year"] else "（建成/首次入住年起算）",
            "现已入囚，气象转衰：须靠向首收水、通风把气引出去，不宜再加封闭。"
            if _rq["reached"] else "尚未入囚；入囚之后向首之气被困，宜提前谋划。"))
    _hs = _ex["he_shi"]
    _f.append("<b>合十</b>　%s" % (("%s。%s" % (_hs["kind"], _hs["note"]))
                                   if _hs["kind"] else "三盘皆不成合十。"))
    _cm = _ex["cheng_men"]
    if _cm["zheng"]:
        _z, _fu = _cm["zheng"], _cm["fu"]
        _f.append("<b>城门</b>　正 %s宫%s山（%s）／副 %s宫%s山（%s）。%s" % (
            _z["gong_name"], _z["shan"], _z["verdict"],
            _fu["gong_name"] if _fu else "—", _fu["shan"] if _fu else "—",
            _fu["verdict"] if _fu else "—", _cm["note"]))
    _fy = _ex["fu_yin"]
    _hit = [(n, _fy[k]) for n, k in (("运盘", "yun"), ("山盘", "shan"), ("向盘", "xiang")) if _fy[k]]
    _f.append("<b>伏反吟</b>　%s" % (
        "；".join("%s%s" % (n, v) for n, v in _hit) + "（按「与洛书元旦盘比对」一派）"
        if _hit else "三盘皆不与元旦盘重合或合十。"))
    _sb, _dj = _ex["san_ban"], _ex["da_jie"]
    _f.append("<b>三般·打劫（只列条件，不断局）</b>　入中 %d/%d/%d；向首%s宫（%s）；双星到向 %s。"
              % (_sb["trio"][0], _sb["trio"][1], _sb["trio"][2], _dj["xiang_gong_name"],
                 "在离坎" if _dj["at_li_kan"] else "不在离坎",
                 "是" if _dj["shuang_xing_dao_xiang"] else "否"))
    h.append("<div class='note'><b>格局细目</b><br>" + "<br>".join(_f) + "</div>")
    jd = pan.get("jian_diag") or {}
    for _k, _lab in (("zuo", "坐山"), ("xiang", "向首")):
        d = jd.get(_k)
        if not d or d.get("kind") in (None, "未定"):
            continue
        good = d.get("ok") is True
        col = "#4a6b47" if good else "#b03a2e"
        h.append("<div class='note' style='border-left-color:%s'>"
                 "<b style='color:%s'>兼向·%s：%s %s</b>　%s</div>"
                 % (col, col, _lab, "可用" if good else "⚠ 不宜", 
                    html.escape(d.get("kind") or ""),
                    html.escape("；".join(d.get("notes") or []))))

    # 坐向定位与替卦说明：改度数到底动了哪一层，写成一张表
    h.append("<h2>坐向定位与替卦说明</h2>")
    h.append("<div class='card' style='padding:13px 15px;font-size:12.5px;line-height:1.85'>")

    def _rng(u):
        c = X.SHAN_CENTER[u]
        return (c - 7.5) % 360, (c + 7.5) % 360

    # 只给了一侧度数时，另一侧按 +180° 推出来显示（与开盘器口径一致）
    _xd, _zd = pan.get("xiang_du"), pan.get("zuo_du")
    if _xd is None and _zd is not None:
        _xd = (_zd + 180) % 360
    elif _zd is None and _xd is not None:
        _zd = (_xd + 180) % 360

    lo_x, hi_x = _rng(xiang)
    lo_z, hi_z = _rng(zuo)
    h.append("<div style='margin-bottom:6px'>向首 <b>%s</b> → <b>%s</b> 山"
             "<span style='color:#8a8378'>（%.1f–%.1f°）</span><br>"
             "坐山 <b>%s</b> → <b>%s</b> 山"
             "<span style='color:#8a8378'>（%.1f–%.1f°）</span>"
             % ("—" if _xd is None else "%.1f°" % _xd, xiang,
                lo_x, hi_x,
                "—" if _zd is None else "%.1f°" % _zd, zuo,
                lo_z, hi_z))
    if _zd is not None:
        _s, _off0, _j, _js = X.shan_by_degree(_zd)
        _off = round(_off0, 1)
        h.append("，偏 <b>%s%.1f°</b>" % ("+" if _off > 0 else "", _off))
        if pan["jian"]:
            h.append("　<span style='color:#b03a2e;font-weight:600'>→ 成兼%s</span>" % _js)
    h.append("</div>")

    def _cell(yn, now, base):
        if yn == now:
            return "%d 不替" % now
        return "<b style='color:#b03a2e'>%d→%d</b>（%s 替）" % (yn, now, base)

    rows = [("运盘", "%d" % pan["yun"], "顺", "—（只由立极运定）"),
            ("山星", _cell(pan["yun_star_zuo"], pan["shan_in"], pan["shan_base"]),
             "顺" if pan["shan_shun"] else "逆", pan["shan_base"]),
            ("向星", _cell(pan["yun_star_xiang"], pan["xiang_in"], pan["xiang_base"]),
             "顺" if pan["xiang_shun"] else "逆", pan["xiang_base"])]
    h.append("<table style='width:100%;border-collapse:collapse;font-size:12px;margin:4px 0 8px'>")
    h.append("<tr style='color:#8a8378'>"
             "<th style='text-align:left;padding:3px 5px;border-bottom:1px solid #dcd3c0'>层</th>"
             "<th style='text-align:left;padding:3px 5px;border-bottom:1px solid #dcd3c0'>入中星</th>"
             "<th style='text-align:center;padding:3px 5px;border-bottom:1px solid #dcd3c0'>顺逆</th>"
             "<th style='text-align:left;padding:3px 5px;border-bottom:1px solid #dcd3c0'>本位山</th></tr>")
    for r in rows:
        h.append("<tr><td style='padding:3px 5px;border-bottom:1px dashed #e2dbcb'>%s</td>"
                 "<td style='padding:3px 5px;border-bottom:1px dashed #e2dbcb'>%s</td>"
                 "<td style='padding:3px 5px;border-bottom:1px dashed #e2dbcb;text-align:center'>%s</td>"
                 "<td style='padding:3px 5px;border-bottom:1px dashed #e2dbcb'>%s</td></tr>"
                 % r)
    h.append("</table>")
    h.append("<div style='color:#6b6459;font-size:11.5px'>顺逆按「入中星本位山」阴阳定，"
             "不按坐山自身阴阳；兼向只换<b>入中之数</b>，不换顺逆。</div>")

    if not pan["jian"]:
        h.append("<div style='color:#6b6459;font-size:11.5px;margin-top:6px'>"
                 "本盘为下卦正盘。下卦<b>只认山、不认度数</b>：向首在 %s 山这 15° 内怎么改，"
                 "盘面都不变；跨出这 15° 或偏过 ±4.5° 才换盘。</div>" % xiang)
    else:
        b = X.build_pan(zuo, yun, cur_yun=cy)
        chg = [pan["cells"][str(g)]["gong"] for g in range(1, 10)
               if b["cells"][str(g)]["shan"] != pan["cells"][str(g)]["shan"]
               or b["cells"][str(g)]["xiang"] != pan["cells"][str(g)]["xiang"]]
        if chg:
            h.append("<div style='font-size:12px;margin-top:6px'>与下卦盘逐宫对照："
                     "<b>%d 宫</b>的星换了（%s）。</div>"
                     % (len(chg), "、".join(chg)))
        else:
            h.append("<div style='font-size:12px;margin-top:6px;color:#6b6459'>"
                     "两层都「不替」，整盘与下卦盘<b>完全一致</b>——起过替卦却看不出变化，"
                     "是替卦里正常的一种，不是没生效。</div>")
        h.append("<div style='color:#6b6459;font-size:11.5px;margin-top:5px'>"
                 "替星由「入中星的本位山」查表，<b>与兼哪一山无关</b>，故兼左兼右同盘。</div>")
    h.append("<div style='border-top:1px dashed #dcd3c0;margin-top:8px;padding-top:6px;"
             "color:#6b6459;font-size:11.5px'>九宫格子钉在罗盘方位上（上＝北），"
             "改坐向<b>不转动格子</b>，变的只是格里的星。</div>")
    h.append("</div>")

    # 主盘
    h.append("<h2>一、宅命盘</h2>")
    h.append("<div class='card'>%s" % svg_pan(pan))
    h.append("<div class='legend' style='text-align:center;margin-top:10px'>")
    h.append("<span><b>左上＝山星</b>（管人丁、健康）</span>")
    h.append("<span><b>右上＝向星</b>（管财禄、事业）</span>")
    h.append("<span><b>底部＝运星</b></span></div>")
    h.append("<div class='legend' style='text-align:center;margin-top:6px'>")
    for k in ("旺", "生", "退", "衰", "死", "煞"):
        h.append("<span style='color:%s'>%s·%s</span>" % (WS_COLOR[k], k,
                 {"旺": "当令", "生": "未来", "退": "刚过", "衰": "衰退",
                  "死": "已死", "煞": "煞气"}[k]))
    h.append("</div>")
    h.append("<div class='legend' style='text-align:center;margin-top:6px'>"
             "金色横条＝坐山宫　蓝色横条＝向首宫</div>")
    h.append("</div>")

    # 布局图
    h.append("<h2>二、内部布局图</h2>")
    h.append("<div class='card'>%s" % svg_layout(pan, advice, shens))
    h.append("<div class='legend' style='text-align:center;margin-top:8px'>"
             "朱框＝本宫山向组合偏凶，宜压不宜旺　绿框＝组合吉利　细线＝无明显组合　红标＝本年五黄</div>")
    h.append("</div>")

    # 流年
    if shens:
        h.append("<h2>三、流年层（%d 年 %s）</h2>" % (shens["year"], shens["gz"]))
        h.append("<div class='card'>")
        h.append("<div class='sub' style='margin-bottom:10px'>年紫白 %d 入中（%s）"
                 "%s</div>" % (shens["year_star"], X.STAR_NAME[shens["year_star"]],
                               "　月紫白 %d 入中" % mstar[0] if mstar else ""))
        h.append(svg_year_pan(shens, mstar))
        h.append("<div class='legend' style='text-align:center;margin-top:8px;line-height:1.7'>"
                 "客星不替换主星——上面的宅盘仍是主导，年星只论生克、不改格局。<br>"
                 "下表「本年」列即年星对本宫原局山星／向星的生克结果。</div>")
        h.append("</div>")
        h.append("<div class='warn'><b>本年方位禁忌</b><br>"
                 "五黄落 <b>%s（%s）</b>：忌动土、忌钻孔、忌长期坐卧；"
                 "该方若为门、床、灶，本年宜静不宜动。<br>"
                 "太岁在 <b>%s</b>，岁破在 <b>%s</b>：太岁可坐不可向，"
                 "岁破宜静不宜动，两方皆忌大动干戈。<br>"
                 "三煞在 <b>%s</b>：三煞方忌动土修造，尤忌开基、拆墙。</div>" % (
                     X.GONG_NAME[shens["wu_huang_gong"]], shens["wu_huang_dir"],
                     shens["tai_sui"], shens["sui_po"], "".join(shens["san_sha"])))

    # 逐宫表
    h.append("<h2 id='zhu'>%s、逐宫解读</h2>" % ("四" if shens else "三"))
    cols = ("<colgroup><col style='width:74px'><col style='width:62px'>"
            "<col style='width:94px'><col style='width:88px'>")
    ths = "<th>宫位</th><th>山／向</th><th>主用</th><th>忌</th>"
    if shens:
        cols += "<col style='width:92px'>"
        ths += "<th>本年</th>"
    cols += "<col></colgroup>"
    ths += "<th>判据</th>"
    h.append("<div class='card' style='padding:12px 8px'><table>"
             + cols + "<tr>" + ths + "</tr>")
    order = [4, 9, 2, 3, 5, 7, 8, 1, 6]
    for g in order:
        cell = pan["cells"][str(g)]
        ad = advice[g]
        tagcls = {"旺": "t-w", "生": "t-s", "退": "t-r", "衰": "t-r",
                  "死": "t-x", "煞": "t-z"}
        loc = "中宫" if g == 5 else "%s·%s" % (cell["gong"], cell["dir"])
        h.append("<tr><td class='n'>%s</td>" % loc)
        h.append("<td class='legend' style='white-space:nowrap'>"
                 "山 <b style='font-size:15px;color:%s'>%d</b> %s<br>"
                 "向 <b style='font-size:15px;color:%s'>%d</b> %s</td>" % (
                     WS_COLOR[ad["ws_s"]], cell["shan"], ad["ws_s"],
                     WS_COLOR[ad["ws_x"]], cell["xiang"], ad["ws_x"]))
        h.append("<td>%s%s</td>" % (
            html.escape(ad["main"]),
            ("<br><span class='legend'>次：%s</span>" % html.escape(ad["sub"])) if ad["sub"] else ""))
        av = list(ad["avoid"])
        wh = bool(shens and shens["year_pan"][str(g)] == 5)
        if wh:
            if "卧室" not in av:
                av.insert(0, "卧室")
        h.append("<td>%s%s</td>" % (
            "、".join(av[:4]) or "—",
            ("<br><b style='color:#b03a2e'>本年五黄到此</b>" if (wh and not shens) else "")))
        if shens:
            h.append("<td style='font-size:12px;line-height:1.6'>%s</td>"
                     % year_cell(cell, shens, pan["yun"], g))
        h.append("<td class='legend'>%s</td></tr>" % "<br>".join(html.escape(r) for r in ad["reasons"]))
    h.append("</table></div>")

    # 通用要点
    h.append("<h2>%s、要点</h2>" % ("五" if shens else "四"))
    h.append("<div class='card'>")
    h.append("<p style='margin:0 0 10px'><b>1. 先看外局，再论内局。</b>玄空的规矩是「形理相配」："
             "当令山星到坐，坐后就必须真有靠（高楼、山、厚墙）；当令向星到向，"
             "向前就必须真见空（水、路、明堂）。外局不合，内局怎么调都是空谈。</p>")
    h.append("<p style='margin:0 0 10px'><b>2. 门、床、灶是三处要害。</b>门纳气，床养人，灶主口食。"
             "三者落在当令星位为得，落在五黄、二黑位为病，落在三七、六七位为争。</p>")
    h.append("<p style='margin:0 0 10px'><b>3. 五黄、二黑宜压不宜旺。</b>二五交加之宫，"
             "安排卫浴、储物、长年不用的房间，是「以污压凶」，比摆任何法器都实在。</p>")
    h.append("<p style='margin:0'><b>4. 流年只调不动。</b>宅盘管二十年，年盘管一年。"
             "年星是客，不替换主星、不改格局，只与本宫原局星论生克："
             "<b>催旺</b>的催动，<b>加重</b>的压下去，<b>五黄</b>的不去动。不必年年大改。</p>")
    h.append("</div>")

    h.append("<div class='note' style='margin-top:26px'>"
             "<b>口径说明</b>　本盘按三元九运沈氏通行法起算：运星入中顺飞；山向星入中后，"
             "回元旦盘本位取同元龙山定顺逆；兼向（偏离山中心 4.5°～7.5°）用替卦，"
             "只换入中之数、不换顺逆。年、月紫白一律顺飞。<br>"
             "玄空各派在下卦与替卦的分界、五黄取阴阳、流年顺逆三处存在分歧，"
             "换口径会得到不同的盘。凡用于实际判断，须先声明所用口径。</div>")

    # 证据分级：SKILL.md §一要求每条结论可归四档；报告里给一张总表，
    # 让读者知道哪几句能当古法引、哪几句是通行法／流派／今人自订。
    h.append("<div class='note' style='margin-top:10px'>"
             "<b>证据分级</b>　"
             "【原文】三元九运、二十四山、替卦诀、紫白诀、太岁／岁破／三煞／五黄方位（历法规则，须附书名）；"
             "【通行法】九宫顺逆飞、格局判定、合十、城门、伏反吟、地运（沈氏一系共识，无单一原典）；"
             "【流派】替卦 4.5°／3° 分界、伏反吟判法、五黄阴阳（须写明哪一派）；"
             "【今人】房间评分权重与颜色适配（本技能自订，不可与古法并列）。</div>")

    h.append("<div class='sub' style='margin-top:18px;text-align:center'>"
             "xuankong-feixing-kaipan · 生成于 %s</div>" % datetime.now().strftime("%Y-%m-%d %H:%M"))
    h.append("</div></body></html>")
    return "".join(h)


# ------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="pan_tu", description="玄空飞星盘面与布局图示")
    ap.add_argument("--zuo", help="坐山")
    ap.add_argument("--du", type=float, help="度数（默认按坐山度；加 --du-is-xiang 则按向首度）")
    ap.add_argument("--du-is-xiang", action="store_true")
    ap.add_argument("--yun", type=int, help="立极元运 1-9")
    ap.add_argument("--year", type=int, help="流年")
    ap.add_argument("--build-year", type=int,
                    help="建成（首次入住）年份，地运入囚按它起算")
    ap.add_argument("--month", type=int, help="流月 1-12")
    ap.add_argument("--jian", action="store_true", help="强制兼向替卦")
    ap.add_argument("--out", help="输出 HTML 路径")
    ap.add_argument("--title", help="标题")
    ap.add_argument("--waiju", help="外局实录：width=1.9,depth=4.5,opp=door|wall|opening|mingtang,"
                                    "through=0,inside=1.05,note=…")
    ap.add_argument("--zhaishi", help="宅史与运程：建成/转手/入宅年份、有无大修、是否换天心（用 \\n 换行）")
    ap.add_argument("--measure", choices=["compass", "phone", "unknown"],
                    help="坐向度数的测量方式：罗盘／手机指南针／未测估算。报告头部据此写明可信度")
    ap.add_argument("--ti-mode", choices=["loose", "strict", "xiagua", "tigua"],
                    help="替卦档位：宽 4.5°／严 3°／强制下卦／强制替卦，写进报告头便于复核")
    ap.add_argument("--demo", action="store_true", help="生成九运示例")
    ap.add_argument("--meta", help="另写一份结构化旁路 JSON（引擎实算的盘与全部入参），"
                                   "供 check_report.py 做取值校验，不给人看")
    a = ap.parse_args(argv)

    if a.demo:
        a.zuo, a.yun, a.year = "子", 9, 2026

    zuo = a.zuo
    jian = a.jian
    zuo_du = xiang_du = None
    if a.du is not None:
        shan, off, j2, _ = X.shan_by_degree(a.du)
        if a.du_is_xiang:
            zuo = X.opposite(shan)
            xiang_du = a.du
            jian = jian or j2
        else:
            zuo = shan
            zuo_du = a.du
            jian = jian or j2
    if not zuo:
        ap.error("请给 --zuo 或 --du")

    yun = a.yun or X.yun_of_year(a.year or datetime.now().year)
    cur_yun = X.yun_of_year(a.year or datetime.now().year)
    # ti_mode 必须真的驱动排盘，不能只当报告上的标签：宽 4.5° 与严 3° 在 3°–4.5°
    # 段结论相反，只改标签不改盘，报告就是在说假话。build_pan 收到 ti_mode 会覆盖 jian。
    pan = X.build_pan(zuo, yun, zuo_du, xiang_du, jian, cur_yun, a.ti_mode)

    shens = None
    mstar = None
    if a.year:
        shens = X.shen_sha(a.year)
        shens["year"] = a.year
        if a.month:
            ms = X.month_star(X.year_gz(a.year)[1], a.month)
            mstar = (ms, X.fly(ms, shun=True))

    wj = parse_waiju(a.waiju)
    if wj:
        xsh = X.opposite(zuo)
        wj.setdefault("xiang", xsh)
        wj.setdefault("du", str(xiang_du if xiang_du is not None else X.SHAN_CENTER[xsh]))
    doc = build_html(pan, shens, mstar, a.title, a.build_year, wj, a.zhaishi,
                     a.measure, a.ti_mode)
    out = a.out or "玄空宅命盘_%s山%s向_%d运.html" % (zuo, X.opposite(zuo), yun)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)
    if a.meta:
        side = {
            "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "args": {"zuo": zuo, "xiang": X.opposite(zuo), "zuo_du": zuo_du, "xiang_du": xiang_du,
                     "jian_arg": bool(a.jian), "ti_mode": a.ti_mode, "yun": yun, "cur_yun": cur_yun,
                     "year": a.year, "month": a.month, "build_year": a.build_year,
                     "measure": a.measure},
            "pan": {"yun": pan["yun"], "cur_yun": pan.get("cur_yun", pan["yun"]),
                    "jian": pan["jian"], "shan_in": pan["shan_in"], "xiang_in": pan["xiang_in"],
                    "shan_shun": pan["shan_shun"], "xiang_shun": pan["xiang_shun"],
                    "pattern": pan["pattern"]["key"],
                    "cells": {str(g): {"gong": pan["cells"][str(g)]["gong"],
                                       "dir": pan["cells"][str(g)]["dir"],
                                       "yun": pan["cells"][str(g)]["yun"],
                                       "shan": pan["cells"][str(g)]["shan"],
                                       "xiang": pan["cells"][str(g)]["xiang"]}
                              for g in range(1, 10)}},
        }
        mdir = os.path.dirname(os.path.abspath(a.meta))
        if mdir and not os.path.isdir(mdir):
            os.makedirs(mdir, exist_ok=True)
        with open(a.meta, "w", encoding="utf-8") as f:
            json.dump(side, f, ensure_ascii=False, indent=2)
    print("已生成：%s" % out)
    print("格局：%s" % pan["pattern"]["key"])
    return out


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("错误：%s" % e, file=sys.stderr)
        sys.exit(1)
