#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空飞星排盘引擎（三元九运 · 下卦 / 替卦 · 年月紫白）

配套技能：`xuankong-feixing-kaipan`

用法示例：
    python xuankong.py pan --zuo 子 --yun 9
    python xuankong.py pan --du 195 --yun 8 --year 2026 --month 6
    python xuankong.py year --year 2026
    python xuankong.py shan                 # 二十四山度数表
    python xuankong.py table                # 九运二十四山格局总表
    python xuankong.py selftest             # 用已知盘面校验引擎

设计口径（与 references/02 一致）：
  1. 运星入中一律顺飞。
  2. 山星 / 向星入中后，先回到「元旦盘本位宫」，取与该山**同元龙**的那一山，
     以该山阴阳定顺逆（阳顺阴逆）。
  3. 五黄无本位宫，直接用坐山 / 向首**本山**的元龙阴阳。
  4. 兼向（偏离山中心 4.5°~7.5°）用替卦：只换入中之数，顺逆仍按第 2 条的
     *原入中星本位山* 阴阳，不按替星自身阴阳。
  5. 年 / 月紫白入中后**一律顺飞**（沈氏通行法）；另有「按元龙阴阳定顺逆」
     的骆钱法一派，本引擎不采用，差异见 references/05。

零第三方依赖（纯标准库）。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# ============================================================ 常量

# 二十四山，自子起顺时针。每山 15°，中心度见 SHAN_CENTER。
SHAN = ["子", "癸", "丑", "艮", "寅", "甲", "卯", "乙",
        "辰", "巽", "巳", "丙", "午", "丁", "未", "坤",
        "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬"]

SHAN_CENTER = {s: (i * 15) % 360 for i, s in enumerate(SHAN)}

# 二十四山所属卦宫（洛书数）
GUA_OF_SHAN = {}
for _s in "壬子癸":
    GUA_OF_SHAN[_s] = 1
for _s in "丑艮寅":
    GUA_OF_SHAN[_s] = 8
for _s in "甲卯乙":
    GUA_OF_SHAN[_s] = 3
for _s in "辰巽巳":
    GUA_OF_SHAN[_s] = 4
for _s in "丙午丁":
    GUA_OF_SHAN[_s] = 9
for _s in "未坤申":
    GUA_OF_SHAN[_s] = 2
for _s in "庚酉辛":
    GUA_OF_SHAN[_s] = 7
for _s in "戌乾亥":
    GUA_OF_SHAN[_s] = 6

# 三元龙：每卦第一山地元、中间天元、第三山人元
YUAN_LONG = {}
for _tri in ("壬子癸", "丑艮寅", "甲卯乙", "辰巽巳",
             "丙午丁", "未坤申", "庚酉辛", "戌乾亥"):
    YUAN_LONG[_tri[0]] = "地"
    YUAN_LONG[_tri[1]] = "天"
    YUAN_LONG[_tri[2]] = "人"

# 阴阳：阳＝乾坤艮巽(天元) 甲庚壬丙(地元) 寅申巳亥(人元)，其余十二山为阴
YANG_SHAN = set("乾坤艮巽" "甲庚壬丙" "寅申巳亥")
YIN_SHAN = set("子午卯酉" "辰戌丑未" "乙辛丁癸")

# 洛书数 → 宫名
GONG_NAME = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中",
             6: "乾", 7: "兑", 8: "艮", 9: "离"}
NAME_GONG = {v: k for k, v in GONG_NAME.items()}

# 各宫三山（元旦盘）
GONG_SHAN = {1: "壬子癸", 2: "未坤申", 3: "甲卯乙", 4: "辰巽巳",
             5: "", 6: "戌乾亥", 7: "庚酉辛", 8: "丑艮寅", 9: "丙午丁"}

# 反查：山 → 卦宫数
SHAN_GONG = {_s: _g for _g, _ss in GONG_SHAN.items() for _s in _ss}

# 飞星路径：中 → 乾 → 兑 → 艮 → 离 → 坎 → 坤 → 震 → 巽
FLY_PATH = [5, 6, 7, 8, 9, 1, 2, 3, 4]

# 九宫打印布局（上南下北，左东右西）：巽4 离9 坤2 / 震3 中5 兑7 / 艮8 坎1 乾6
GRID = [[4, 9, 2], [3, 5, 7], [8, 1, 6]]

GONG_DIR = {1: "正北", 2: "西南", 3: "正东", 4: "东南", 5: "中宫",
            6: "西北", 7: "正西", 8: "东北", 9: "正南"}

STAR_NAME = {1: "一白贪狼", 2: "二黑巨门", 3: "三碧禄存", 4: "四绿文曲",
             5: "五黄廉贞", 6: "六白武曲", 7: "七赤破军", 8: "八白左辅",
             9: "九紫右弼"}
STAR_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土",
           6: "金", 7: "金", 8: "土", 9: "火"}
STAR_COLOR = {1: "白", 2: "黑", 3: "碧", 4: "绿", 5: "黄",
              6: "白", 7: "赤", 8: "白", 9: "紫"}

# 替卦诀：子癸并甲申，贪狼一路行；壬卯乙未坤，五位为巨门；
#         乾亥辰巽巳，连戌武曲名；酉辛丑艮丙，天星说破军；寅午庚丁上，右弼四星临。
TIGUA = {}
for _s in "子癸甲申":
    TIGUA[_s] = 1
for _s in "壬卯乙未坤":
    TIGUA[_s] = 2
for _s in "乾亥辰巽巳戌":
    TIGUA[_s] = 6
for _s in "酉辛丑艮丙":
    TIGUA[_s] = 7
for _s in "寅午庚丁":
    TIGUA[_s] = 9

# 三元九运起止（以立春为界）
YUN_START = {1: 1864, 2: 1884, 3: 1904, 4: 1924, 5: 1944,
             6: 1964, 7: 1984, 8: 2004, 9: 2024}
SAN_YUAN = {1: "上元", 2: "上元", 3: "上元", 4: "中元", 5: "中元",
            6: "中元", 7: "下元", 8: "下元", 9: "下元"}
YUN_GUA = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾",
           7: "兑", 8: "艮", 9: "离"}
YUN_WX = {1: "水", 2: "土", 3: "木", 4: "木", 5: "土",
          6: "金", 7: "金", 8: "土", 9: "火"}

# 十二地支 → 圆周度数（子 0°，顺时针每支 30°）
ZHI_DEG = {"子": 0, "丑": 30, "寅": 60, "卯": 90, "辰": 120, "巳": 150,
           "午": 180, "未": 210, "申": 240, "酉": 270, "戌": 300, "亥": 330}
ZHI_LIST = list("子丑寅卯辰巳午未申酉戌亥")

# 三煞：寅午戌煞北(亥子丑)、申子辰煞南(巳午未)、巳酉丑煞东(寅卯辰)、亥卯未煞西(申酉戌)
SAN_SHA = {
    "寅": ["亥", "子", "丑"], "午": ["亥", "子", "丑"], "戌": ["亥", "子", "丑"],
    "申": ["巳", "午", "未"], "子": ["巳", "午", "未"], "辰": ["巳", "午", "未"],
    "巳": ["寅", "卯", "辰"], "酉": ["寅", "卯", "辰"], "丑": ["寅", "卯", "辰"],
    "亥": ["申", "酉", "戌"], "卯": ["申", "酉", "戌"], "未": ["申", "酉", "戌"],
}


# ============================================================ 基础工具
def mod9(n):
    """把任意整数归一化到 1-9（洛书循环）。"""
    return (n - 1) % 9 + 1


def fly(center, shun=True):
    """入中之数 center，按洛书路径飞布九宫，返回 {宫数: 星数}。
    阳顺阴逆：shun=True 逐宫 +1，shun=False 逐宫 -1。"""
    step = 1 if shun else -1
    return {g: mod9(center + step * i) for i, g in enumerate(FLY_PATH)}


def yang_of(shan):
    if shan in YANG_SHAN:
        return True
    if shan in YIN_SHAN:
        return False
    raise ValueError("不是二十四山：%r" % shan)


def same_yuan_shan(gong, yuan):
    """在指定宫的三山裡，找出与 yuan（天/地/人）同元龙的那一山。
    宫为 5（中宫）时无山可返，返回 None。"""
    for s in GONG_SHAN.get(gong, ""):
        if YUAN_LONG[s] == yuan:
            return s
    return None


def shan_by_degree(du, thr=4.5):
    """度数 → (山名, 山内相对偏移, 是否兼向, 兼哪一山)

    thr 为起兼向的阈值（度）。默认 4.5（沈氏软件常用宽派），
    传 3.0 为《沈氏玄空学》原文的严派口径。见 ti_resolve。
    """
    du = du % 360
    center = SHAN_CENTER["子"]
    rel = (du - center + 180) % 360 - 180        # 相对子山中心
    idx = int((du + 7.5) % 360 // 15)            # 0=子, 1=癸, ...
    shan = SHAN[idx]
    off = (du - SHAN_CENTER[shan] + 180) % 360 - 180
    jian = abs(off) > thr                         # 中心 2×thr 内为下卦
    if not jian:
        return shan, off, False, ""
    # 兼向：偏向顺时针方向的邻山为「兼下」，逆时针为「兼上」
    if off > 0:
        nxt = SHAN[(idx + 1) % 24]
    else:
        nxt = SHAN[(idx - 1) % 24]
    return shan, off, True, nxt


def opposite(shan):
    """对宫之山（同元龙）。"""
    i = SHAN.index(shan)
    return SHAN[(i + 12) % 24]


# ============================================================ 兼向可用性
# 兼向三道闸：出卦 / 阴阳差错 / 空亡。三条全过才叫「一家骨肉」，可用。
#
# ⚠️ 「夫妇配合」这一条的两种读法：
#   按字面读成「兼的两山须同元龙」，则相邻两山永远不同元龙
#   （每宫三山的次序固定是 地—天—人），等于无一可兼。
#   故此处按「一阴一阳」实行，与「一家骨肉」是一回事。
#
# 机检结果（48 种兼法里 16 种过闸）：
#   每宫三山是「地元—天元—人元」。阴阳按宫分两类——
#     四正宫（坎震离兑）：地阳、天阴、人阴
#     四隅宫（艮巽坤乾）：地阴、天阳、人阳
#   于是同宫只有「地元↔天元」一阴一阳，人元与两侧邻山**必然同阴阳**。
#   结论：每宫唯一可用的兼法是地元兼天元（或其反），人元八山永不可兼。
#   这与旧说「人元龙不兼」相合；与「地元八山不可兼」不同，不要混。
def jian_diag(shan, jian_shan="", off=None):
    """兼向可用性诊断。返回 dict。

    三道闸：
      出卦   兼的两山不同宫（跨卦）。旧说「出卦家贫乏」
      差错   兼的两山同阴或同阳。即阴阳差错
      空亡   偏离山中心 >7.0°，已贴近山界（±7.5°），不宜下盘
    """
    kong = (off is not None) and abs(off) > 7.0
    if not jian_shan:
        notes = []
        if kong:
            notes.append("偏差 %.1f°，贴近山界 ±7.5°，属空亡，不宜下盘" % off)
        return {"ok": (not kong), "chu": False, "cha": False, "kong": kong,
                "kind": "空亡" if kong else "下卦", "notes": notes}

    g1, g2 = SHAN_GONG[shan], SHAN_GONG[jian_shan]
    chu = g1 != g2
    yang = yang_of(shan)
    cha = yang == yang_of(jian_shan)

    notes = []
    if chu:
        notes.append("出卦：%s 在%s宫、%s 在%s宫，跨卦兼"
                     % (shan, GONG_NAME[g1], jian_shan, GONG_NAME[g2]))
    if cha:
        notes.append("阴阳差错：%s、%s 同为%s山"
                     % (shan, jian_shan, "阳" if yang else "阴"))
    if kong:
        notes.append("偏差 %.1f°，贴近山界，兼而近空亡" % off)

    ok = not (chu or cha or kong)
    if ok:
        notes.append("一家骨肉：%s兼%s，同宫、一阴一阳，此兼可用于实践"
                     % (shan, jian_shan))
    kind = "可用" if ok else "+".join(
        n for n, f in (("出卦", chu), ("差错", cha), ("空亡", kong)) if f)
    return {"ok": ok, "chu": chu, "cha": cha, "kong": kong,
            "kind": kind, "notes": notes}


def yun_of_year(year):
    """公历年所在元运（以立春为界，此处按年份近似，具体到日由调用方处理）。"""
    if year < 1864 or year > 2043:
        # 180 年一轮回，向前/向后折算
        year = 1864 + (year - 1864) % 180
    return (year - 1864) // 20 + 1


def year_range(yun):
    y = YUN_START[yun]
    return y, y + 19


# ============================================================ 年 / 月紫白
def year_star(year):
    """流年紫白入中之星。
    下元甲子(1984)七赤入中，逐年逆行星序。
    等价公式：((7 - (year - 1984) - 1) mod 9) + 1
    校验：1984→7，2004→5，2009→9，2023→4，2024→3，2025→2，2026→1。"""
    return mod9(7 - (year - 1984))


def year_gz(year):
    """公历年 → 年干支（以立春为界的近似，仅用于取年支）。"""
    base = 1984  # 甲子
    i = (year - base) % 60
    gan = "甲乙丙丁戊己庚辛壬癸"[i % 10]
    zhi = ZHI_LIST[i % 12]
    return gan + zhi


def month_star(year_zhi, month_no):
    """流月紫白入中之星。month_no：1=正月(寅月，立春起) … 12=丑月。
    子午卯酉年正月八白，寅申巳亥年正月二黑，辰戌丑未年正月五黄；逐月逆推。"""
    if year_zhi in "子午卯酉":
        start = 8
    elif year_zhi in "寅申巳亥":
        start = 2
    else:
        start = 5
    return mod9(start - (month_no - 1))


# ============================================================ 排盘核心
def build_pan(zuo, yun, zuo_du=None, xiang_du=None, jian=False, cur_yun=None,
              ti_mode=None):
    """排出完整宅命盘。

    参数：
      zuo      坐山（二十四山之一）
      yun      立极元运 1-9（决定盘面：运盘、山盘、向盘、格局）
      zuo_du   坐山度数（提供给定时用，可省）
      xiang_du 向首度数（同上）
      jian     是否强制按兼向（替卦）起盘；None/False 时按度数自动判
      cur_yun  当前元运 1-9（决定各星「现在」的旺衰）。缺省同立极运，
               实际调用时应传当前年所属元运——盘不变，旺衰随运退气。
      ti_mode  替卦四模式 loose/strict/xiagua/tigua。给了就以它为准，
               覆盖 jian 开关（模式是用户显式选择，优先级最高）。
    """
    if zuo not in SHAN:
        raise ValueError("坐山必须是二十四山之一：%s" % "".join(SHAN))
    if not 1 <= yun <= 9:
        raise ValueError("元运必须是 1-9")

    xiang = opposite(zuo)
    yz = YUAN_LONG[zuo]      # 坐山元龙
    xz = YUAN_LONG[xiang]    # 向首元龙（必与坐山同元）

    # 替卦模式优先于 jian 开关
    ti = None
    if ti_mode:
        du_for_ti = zuo_du if zuo_du is not None else (
            (xiang_du + 180) % 360 if xiang_du is not None else None)
        ti = ti_resolve(ti_mode, du_for_ti, zuo)
        if ti["jian"] is not None:
            jian = ti["jian"]

    # ① 运盘：当运星入中顺飞
    yun_pan = fly(yun, shun=True)

    # ② 山星：坐山所在宫的运星入中
    yun_star_at_zuo = yun_pan[GUA_OF_SHAN[zuo]]
    # ③ 向星：向首所在宫的运星入中
    yun_star_at_xiang = yun_pan[GUA_OF_SHAN[xiang]]

    def judge(center_star, yuan, ben_shan):
        """返回 (本位山, 是否顺飞)。五黄无宫，用本山元龙。"""
        if center_star == 5:
            return ben_shan, yang_of(ben_shan)
        base = same_yuan_shan(center_star, yuan)
        if base is None:                      # 理论上不会发生
            base = ben_shan
        return base, yang_of(base)

    shan_base, shan_shun = judge(yun_star_at_zuo, yz, zuo)
    xiang_base, xiang_shun = judge(yun_star_at_xiang, xz, xiang)

    # ④ 替卦：入中之数换成替星，顺逆不变
    shan_in = TIGUA[shan_base] if jian else yun_star_at_zuo
    xiang_in = TIGUA[xiang_base] if jian else yun_star_at_xiang
    ti_note = []
    if jian:
        if shan_in != yun_star_at_zuo:
            ti_note.append("山星 %d→%d（%s 替）" % (yun_star_at_zuo, shan_in, shan_base))
        else:
            ti_note.append("山星 %d 不替" % shan_in)
        if xiang_in != yun_star_at_xiang:
            ti_note.append("向星 %d→%d（%s 替）" % (yun_star_at_xiang, xiang_in, xiang_base))
        else:
            ti_note.append("向星 %d 不替" % xiang_in)

    shan_pan = fly(shan_in, shan_shun)
    xiang_pan = fly(xiang_in, xiang_shun)

    # ⑤ 兼向可用性诊断。判兼山与空亡都要度数，没有度数只能报「未定」
    # 阈值必须跟替卦档位走：严派 3° 时 3.5° 已是兼向，若这里仍用默认 4.5°，
    # 就会出现「盘按替卦起、诊断却说下卦」的自相矛盾。
    _thr = TI_THR.get(ti_mode or "loose", 4.5)

    def _diag(du, u_shan):
        if du is None:
            return {"ok": None, "chu": None, "cha": None, "kong": None,
                    "kind": "未定", "notes": ["未给度数，空亡与兼山无法判"]}
        s, off, _j, js = shan_by_degree(du, _thr)
        if s != u_shan:
            return {"ok": None, "chu": None, "cha": None, "kong": None,
                    "kind": "矛盾",
                    "notes": ["度数 %.1f° 落在%s山，与所给%s山不符" % (du, s, u_shan)]}
        return jian_diag(u_shan, js, off)

    jian_diag_map = {"zuo": _diag(zuo_du, zuo), "xiang": _diag(xiang_du, xiang)}

    cells = {}
    for g in range(1, 10):
        cells[g] = {
            "gong": GONG_NAME[g],
            "dir": GONG_DIR[g],
            "yun": yun_pan[g],
            "shan": shan_pan[g],
            "xiang": xiang_pan[g],
        }

    g_zuo = GUA_OF_SHAN[zuo]
    g_xiang = GUA_OF_SHAN[xiang]
    pattern = judge_pattern(cells, yun, g_zuo, g_xiang)

    return {
        "zuo": zuo, "xiang": xiang,
        "zuo_du": zuo_du, "xiang_du": xiang_du,
        "jian": bool(jian), "ti_note": ti_note,
        "ti_mode": ti_mode, "ti": ti,
        "jian_diag": jian_diag_map,
        "zuo_yuan": yz, "xiang_yuan": xz,
        "yun": yun,
        "yun_star_zuo": yun_star_at_zuo,
        "yun_star_xiang": yun_star_at_xiang,
        "shan_in": shan_in, "xiang_in": xiang_in,
        "shan_shun": shan_shun, "xiang_shun": xiang_shun,
        "shan_base": shan_base, "xiang_base": xiang_base,
        "cells": {str(k): v for k, v in cells.items()},
        "cur_yun": cur_yun or yun,
        "pattern": pattern,
        "g_zuo": g_zuo, "g_xiang": g_xiang,
    }


def wang_shuai(star, yun):
    """星在当运下的旺衰。返回 (级别, 序位说明)。"""
    d = (star - yun) % 9          # 0 当令，1 未来，8 刚退，7 更早，6 更早
    if star == 5 and yun != 5:
        return "煞", "五黄"
    if d == 0:
        return "旺", "当令"
    if d == 1:
        return "生", "生气（未来之气）"
    if d == 8:
        return "退", "退气（刚过）"
    if d == 7:
        return "衰", "衰气"
    if d == 6:
        return "死", "死气"
    return "煞", "煞气"


def judge_pattern(cells, yun, g_zuo, g_xiang):
    """四大格局判定：旺山旺向 / 上山下水 / 双星会坐 / 双星会向 / 平局。"""
    sz = cells[g_zuo]["shan"]      # 坐宫山星
    sx = cells[g_zuo]["xiang"]     # 坐宫向星
    xz = cells[g_xiang]["shan"]    # 向宫山星
    xx = cells[g_xiang]["xiang"]   # 向宫向星

    if sz == yun and xx == yun:
        return {"key": "旺山旺向", "desc": "当令山星到坐、当令向星到向，丁财两旺之局。"
                "须坐后实（山、高楼、厚墙）、向前空（水、明堂、开阔）。"}
    if sx == yun and xz == yun:
        return {"key": "上山下水", "desc": "当令山星下水、当令向星上山，山水颠倒，主损丁破财。"
                "若外局恰为「坐空朝满」（后临水、前见山）反而合局，古称倒骑龙。"}
    if sz == yun and sx == yun:
        return {"key": "双星会坐", "desc": "山向两旺星齐会坐宫，旺丁不旺财。"
                "坐后宜「山外有水」或后见水复见山，方免财气薄弱。"}
    if xz == yun and xx == yun:
        return {"key": "双星会向", "desc": "山向两旺星齐会向宫，旺财而丁星下水。"
                "向前宜「水外有山」——明堂见水、水外见案山楼宇，则财丁兼收。"}
    # 一运、九运的正向下卦没有四正格局，会落到这里
    return {"key": "平局", "desc": "当令星未成四正格局，须逐宫看山向星的旺衰与实地配合，"
                                  "不能一句话定全局。"}


# ============================================================ 替卦四模式
# 这处分歧要么做成开关，要么写死一个阈值；写死等于替用户选了师承。
# 理由很实在：偏 4° 时，宽派起替卦、严派仍是下卦，盘面可能整盘不同。
# 写死一个值等于替用户做了师承选择，且用户无从察觉。
#   宽松 ±4.5°  现代通行的常用值
#   严格 ±3.0°  《沈氏玄空学》原文口径
#   强制下卦 / 强制替卦  供「两种盘都排出来对事取准」的用法
TI_THR = {"loose": 4.5, "strict": 3.0}
TI_MODES = ("loose", "strict", "xiagua", "tigua")


def ti_resolve(mode, du, shan):
    """按替卦模式判定「起不起替卦、兼哪一山」。

    du 传坐山或向首度数皆可——两者相差 180°，偏移的绝对值相同。
    返回 dict：mode / thr / jian / jian_shan / off / kind / note
    """
    mode = mode or "loose"
    if mode not in TI_MODES:
        raise ValueError("替卦模式只能是 %s" % "/".join(TI_MODES))
    if du is None:
        return {"mode": mode, "thr": TI_THR.get(mode), "jian": None,
                "jian_shan": "", "off": None, "kind": "未定",
                "note": "未给度数，替卦无法判"}
    du = du % 360
    s, off, _j, js = shan_by_degree(du)
    # 容错：调用方常把「向首度数」直接传进来。落在对宫山时自动折回坐山侧。
    if s != shan and s == opposite(shan):
        du = (du + 180) % 360
        s, off, _j, js = shan_by_degree(du)
    if s != shan:
        return {"mode": mode, "thr": TI_THR.get(mode), "jian": None,
                "jian_shan": "", "off": off, "kind": "矛盾",
                "note": "度数 %.1f° 落在%s山，与所给%s山不符" % (du, s, shan)}

    idx = SHAN.index(shan)
    if mode == "xiagua":
        return {"mode": mode, "thr": None, "jian": False, "jian_shan": "",
                "off": off, "kind": "强制下卦",
                "note": "强制下卦：偏 %.1f°，仍按下卦起盘" % off}
    if mode == "tigua":
        # 正中山心（off=0）时无邻可兼，按顺时针取一山并注明
        js2 = js
        if not js2:
            js2 = SHAN[(idx + 1) % 24] if off >= 0 else SHAN[(idx - 1) % 24]
        note = "强制替卦：偏 %.1f°，按兼%s起盘" % (off, js2)
        if not js2 or abs(off) < 0.05:
            note += "（度数为山心正中，无邻可兼，此处默认兼顺时针一侧，须人工确认）"
        return {"mode": mode, "thr": None, "jian": True, "jian_shan": js2,
                "off": off, "kind": "强制替卦", "note": note}

    thr = TI_THR[mode]
    jian = abs(off) > thr
    return {"mode": mode, "thr": thr, "jian": jian, "jian_shan": js if jian else "",
            "off": off, "kind": ("替卦" if jian else "下卦"),
            "note": "偏 %+.1f°，阈值 ±%.1f° → %s" % (off, thr, "替卦" if jian else "下卦")}


# ============================================================ 地运与入囚
# 沈氏原文：「令星入囚者，向上之令星，流布至于中宫是也。」
# 地运长短以「向星入中」之运为断，每运 20 年。
# 机检：本公式与公开的二十四山地运表（巽20/卯40/坤60/子80/午100/艮120/酉140/乾160）
#       在 24 山 × 9 运 = 216 条上完全一致，见 verify_js.py。
def di_yun(pan):
    """地运年限与入囚运。入囚运恒等于向星入中之数。"""
    yun, xi = pan["yun"], pan["xiang_in"]
    d = (xi - yun) % 9
    if d == 0:
        # 只有替卦会走到这里：下卦的向星入中之数取自运盘，运盘里立极星只在中宫，
        # 到不了向宫，故 (xi-yun)%9 必不为 0。替卦把向星换成令星，就成了「令星入中」。
        return {"years": None, "qiu_yun": xi, "special": True, "immediate": True,
                "note": "向星入中之数 %d 正等于立极运（替卦换数所致）。令星入中为囚，"
                        "本宅当运即囚、地运不出一运；古法未列替卦地运表，"
                        "此条按「令星入中为囚」推，标为待核" % xi}
    return {"years": d * 20, "qiu_yun": xi, "special": False, "immediate": False,
            "note": "向星 %d 入中 → %d 运入囚，跨 %d 运 × 20 年" % (xi, xi, d)}


def ru_qiu(pan, cur_yun=None, build_year=None, cur_year=None):
    """是否已入囚。给了建成/入住年份与当前年份时按年判，否则按元运近似。"""
    dy = di_yun(pan)
    cur = cur_yun or pan.get("cur_yun") or pan["yun"]
    qy = dy["qiu_yun"]
    year = None
    note = dy["note"]
    if build_year is not None and dy["years"] is not None:
        year = build_year + dy["years"]
        reached = (cur_year is not None and cur_year >= year)
        if cur_year is None:
            note += "；未给当前年份，入囚与否按元运近似"
            reached = ((cur - pan["yun"]) % 9) >= ((qy - pan["yun"]) % 9)
    else:
        # 元运近似：只在一轮 180 年内可靠，跨轮须用年份
        reached = ((cur - pan["yun"]) % 9) >= ((qy - pan["yun"]) % 9)
    return {"years": dy["years"], "qiu_yun": qy, "special": dy["special"],
            "reached": bool(reached), "year": year, "note": note}


# ============================================================ 合十
# 沈氏「夫妇合十」两种可算的情形：
#   全局合十：九宫每宫山星与运星（或向星与运星）相加皆十。山盘合十主旺丁，向盘合十主旺财。
#   对宫合十：坐向两宫的运星相加为十，且山星与向星交叉相加亦为十。
# 实测：全局合十共 24 局（山盘 12 + 向盘 12），与《沈氏玄空学》所列 24 山向清单
#       逐条吻合（一运乾巽巳亥、二运丑未、三运子午癸丁、四六运甲庚、
#       七运子午癸丁、八运丑未、九运乾巽巳亥）。见 verify_js.py。
# 「形局上的天心十道」不可由盘面判，本函数不涉及。
def he_shi(pan):
    c = pan["cells"]
    shan_q = all(c[str(g)]["shan"] + c[str(g)]["yun"] == 10 for g in range(1, 10))
    xiang_q = all(c[str(g)]["xiang"] + c[str(g)]["yun"] == 10 for g in range(1, 10))
    gz, gx = pan["g_zuo"], pan["g_xiang"]
    dui = (c[str(gz)]["yun"] + c[str(gx)]["yun"] == 10
           and c[str(gz)]["shan"] + c[str(gx)]["xiang"] == 10
           and c[str(gz)]["xiang"] + c[str(gx)]["shan"] == 10)
    kind = ("山盘合十" if shan_q else "向盘合十" if xiang_q
            else "对宫合十" if dui else "")
    note = {"山盘合十": "九宫山星与运星全合十，通气主旺丁，宜居家。",
            "向盘合十": "九宫向星与运星全合十，通气主旺财，宜商用。",
            "对宫合十": "坐向两宫运星及山向星交叉合十，通气但力较全局合十为弱。",
            "": "本盘不构成合十。"}[kind]
    if kind == "对宫合十" and pan["yun"] == 5:
        note = ("五运运盘即元旦盘，对宫本皆合十，故此象在五运无区分度，"
                "只是通例，不能当吉格加分。")
    return {"shan_quan": shan_q, "xiang_quan": xiang_q, "dui_gong": dui,
            "kind": kind, "note": note}


# ============================================================ 城门诀
# 城门在向首宫的左右两邻宫。与向宫洛书数成「生成」关系（差五：一六、二七、三八、四九）
# 者为正城门，另一邻宫为副城门；取山按「与向首同元龙」。
# 机检一例：丙山壬向，壬属地元龙，坎宫邻乾宫（六）与艮宫（八），1-6 成生成 → 正城门乾宫，
#           乾宫地元山为戌 → 正城门戌。与外部资料所载「丙山壬向·正城门戌」一致。
GONG_NEIGHBOR = {1: (6, 8), 2: (9, 7), 3: (8, 4), 4: (3, 9), 5: (),
                 6: (7, 1), 7: (2, 6), 8: (1, 3), 9: (4, 2)}


def cheng_men(pan, cur_yun=None):
    cur = cur_yun or pan.get("cur_yun") or pan["yun"]
    gx = pan["g_xiang"]
    yuan = YUAN_LONG[pan["xiang"]]
    c = pan["cells"]

    def one(g):
        s = same_yuan_shan(g, yuan)
        yw = wang_shuai(c[str(g)]["yun"], cur)[0]
        xw = wang_shuai(c[str(g)]["xiang"], cur)[0]
        live = (yw in ("旺", "生")) or (xw in ("旺", "生"))
        return {"gong": g, "gong_name": GONG_NAME[g], "shan": s or "",
                "yun_star": c[str(g)]["yun"], "xiang_star": c[str(g)]["xiang"],
                "yun_ws": yw, "xiang_ws": xw,
                "verdict": "可开可纳" if live else "宜闭宜实",
                "why": ("运星%s、向星%s，%s。"
                        % (yw, xw, "有旺生之气，可补向首之不足" if live
                           else "皆衰死，此门开之无益，宜闭宜实"))}

    nb = GONG_NEIGHBOR[gx]
    zheng = fu = None
    for g in nb:
        if abs(g - gx) == 5:
            zheng = one(g)
        else:
            fu = one(g)
    out = {"zheng": zheng, "fu": fu,
           "note": "城门取「与向首同元龙」之山（%s元龙）。各家取山不一，此说须注明。"
                   % yuan}
    return out


# ============================================================ 伏吟反吟
# 与洛书元旦盘（五入中顺飞）比对：
#   某盘各宫之数与元旦盘全同 → 伏吟；各宫之数皆与元旦盘合十 → 反吟。
# 等价判据（机检）：入中之数为五、顺飞则伏吟，逆飞则反吟。故只可能是五黄入中之盘。
def fu_yin(pan):
    yuan = fly(5, True)
    c = pan["cells"]

    def kind_of(key):
        if all(c[str(g)][key] == yuan[g] for g in range(1, 10)):
            return "伏吟"
        if all(c[str(g)][key] + yuan[g] == 10 for g in range(1, 10)):
            return "反吟"
        return ""

    return {"yun": kind_of("yun"), "shan": kind_of("shan"),
            "xiang": kind_of("xiang")}


# ============================================================ 房间评分
# ⚠️ 本段是【今人·本技能自订】，非古法。权重要点：
#   ① 山星管人丁、向星管财禄，故卧室类偏重山星、客厅商铺类偏重向星；
#   ② 组合吉凶另计，因为它与旺衰是两条独立信息；
#   ③ 流年只作加减，不改结论；
#   ④ 卫生间、储物间以「压凶」为用，组合凶反而不罚，吉星落此反算浪费。
WS_SCORE = {"旺": 34, "生": 26, "退": 2, "衰": -8, "死": -16, "煞": -24}
COMBO_SCORE = {"吉": 16, "平": 0, "凶": -20}
YEAR_SCORE = {"催旺": 12, "无碍": 2, "中平": 0, "暂解": 2, "反制": 4,
              "耗": -4, "受制": -8, "加重": -16}
# 房间：(山星权重, 向星权重, 组合权重, 五黄罚系数, 是否压凶用房)
ROOMS = [
    ("主卧", 0.45, 0.15, 0.20, 1.0, False),
    ("次卧", 0.42, 0.15, 0.20, 0.9, False),
    ("儿童房", 0.42, 0.12, 0.20, 1.0, False),
    ("书房", 0.35, 0.20, 0.25, 0.8, False),
    ("客厅", 0.20, 0.35, 0.20, 0.7, False),
    ("餐厅", 0.15, 0.32, 0.20, 0.7, False),
    ("厨房", 0.20, 0.20, 0.30, 1.0, False),
    ("大门", 0.20, 0.40, 0.20, 0.8, False),
    ("阳台", 0.12, 0.26, 0.12, 0.5, False),
    ("神位", 0.30, 0.30, 0.25, 1.0, False),
    ("卫生间", 0.06, 0.06, 0.10, 0.3, True),
    ("储物间", 0.05, 0.05, 0.06, 0.3, True),
]


def rate_rooms(pan, year, cur_yun=None):
    """按宅盘给 12 类房间在九宫的分数（0-100）与五级评语。"""
    cur = cur_yun or pan.get("cur_yun") or pan["yun"]
    s = shen_sha(year)
    ys_pan = s["year_pan"]
    c = pan["cells"]
    rows = []
    for g in range(1, 10):
        cell = c[str(g)]
        ys_g = ys_pan[str(g)]
        ws_s = wang_shuai(cell["shan"], cur)[0]
        ws_x = wang_shuai(cell["xiang"], cur)[0]
        kind = combo_kind(cell["shan"], cell["xiang"])
        # 流年档：取山向两星中较严的一档
        lv = worse_lv(liunian_judge(cell["shan"], ys_g, cur)[2],
                      liunian_judge(cell["xiang"], ys_g, cur)[2])
        rows.append({"g": g, "gong": cell["gong"], "dir": cell["dir"],
                     "shan": cell["shan"], "xiang": cell["xiang"], "yun": cell["yun"],
                     "ws_s": ws_s, "ws_x": ws_x, "combo": kind,
                     "year_lv": lv, "wu_huang": g == s["wu_huang_gong"],
                     "rooms": {}})
    for name, a, b, k, w5, invert in ROOMS:
        for r in rows:
            sc = 46 + a * WS_SCORE[r["ws_s"]] + b * WS_SCORE[r["ws_x"]]
            ck = r["combo"]
            cs = COMBO_SCORE[ck] * (1 if not invert else -0.4)
            sc += k * cs
            sc += 0.5 * YEAR_SCORE.get(r["year_lv"], 0)
            # 同星重叠不在组合表里：双旺相叠为吉，双死双煞为凶，各给一档
            if r["shan"] == r["xiang"]:
                if r["ws_s"] in ("旺", "生"):
                    sc += 8
                elif r["ws_s"] in ("死", "煞"):
                    sc -= 8
            if r["wu_huang"]:
                sc -= 18 * w5
            sc = max(0.0, min(100.0, sc))
            r["rooms"][name] = {"score": round(sc, 1), "level": room_level(sc)}
    return {"rows": rows, "note": "评分为本技能自订，权重见 references/08，非古法"}


def room_level(sc):
    """五级评语。阈值经九运 24 山实跑校准：九运只有九紫当令、一白生气，
    其余七宫本就退死，若按高分区间划级，一张盘会出现七处「忌」，
    对选房毫无指导意义。故把「可／慎」区间放宽，只让真正双衰五黄的宫落到「忌」。"""
    if sc >= 75:
        return "优"
    if sc >= 60:
        return "良"
    if sc >= 45:
        return "可"
    if sc >= 32:
        return "慎"
    return "忌"


COMBO_BAD = {"5|5", "2|2", "3|3", "2|5", "5|9", "3|7", "6|7", "7|9",
             "2|3", "5|7"}
COMBO_GOOD = {"1|6", "1|4", "4|9", "6|8", "8|9", "1|9", "2|8"}


def combo_kind(a, b):
    """两星组合吉凶粗分类。键与 xk_engine.js 的 BAD_COMBO/GOOD_COMBO 同构，
    改动必须两边一起改，否则评分与卡片会各说一套。"""
    k = "%d|%d" % (min(a, b), max(a, b))
    if k in COMBO_BAD:
        return "凶"
    if k in COMBO_GOOD:
        return "吉"
    if 5 in (a, b):
        return "凶"
    return "平"


def worse_lv(a, b):
    order = ["催旺", "无碍", "暂解", "反制", "中平", "耗", "受制", "加重"]
    ia = order.index(a) if a in order else 4
    ib = order.index(b) if b in order else 4
    return a if ia >= ib else b


# ============================================================ 汇总判定
def san_ban_facts(pan):
    """三般卦「事实罗列」，不作是/否判定。

    只把三个入中之数（运星/山星/向星）与其所属三元组摆出来。
    ⚠️ 三般卦与七星打劫是本领域判法分歧最大的一处：沈氏「真打劫四十八局」
    与今日软件按「入中三星同组」筛出的局数并不相等（本引擎实算为父母 54 局、
    连珠 18 局），故此处只列条件，不下「成局」之断。见 references/03 §六。
    """
    trio = [pan["yun"], pan["shan_in"], pan["xiang_in"]]
    # 父母三般：147/258/369 按模三同余分组；连珠三般：123/456/789 按三运连排分组
    g147 = {1: "一四七", 2: "二五八", 3: "三六九"}
    g123 = {1: "一二三", 2: "四五六", 3: "七八九"}
    f147 = lambda n: g147[(n - 1) % 3 + 1]
    f123 = lambda n: g123[(n - 1) // 3 + 1]
    return {"trio": trio,
            "fumu": [f147(n) for n in trio],
            "lianzhu": [f123(n) for n in trio],
            "fumu_same": len({f147(n) for n in trio}) == 1,
            "lianzhu_same": len({f123(n) for n in trio}) == 1,
            "note": "仅列入中三数所属之组；是否构成三般卦须按师承判，本工具不断。"}


def da_jie_facts(pan):
    """七星打劫的三项条件事实（不作「真打劫」断语）。"""
    gx = pan["g_xiang"]
    c = pan["cells"]
    shuang = (c[str(gx)]["shan"] == pan["yun"] and c[str(gx)]["xiang"] == pan["yun"])
    return {"xiang_gong": gx, "xiang_gong_name": GONG_NAME[gx],
            "at_li_kan": gx in (9, 1),
            "shuang_xing_dao_xiang": shuang,
            "trio": san_ban_facts(pan)["trio"],
            "note": "条件：①向首在离或坎宫 ②入中三星成父母三般 ③双星到向。"
                    "三项齐备亦须峦头配合，且此局各派争议极大，本工具只列条件。"}


def judge_extra(pan, cur_yun=None, build_year=None, cur_year=None):
    """一次取回全部派生判定，供开盘器与命令行共用。"""
    cur = cur_yun or pan.get("cur_yun") or pan["yun"]
    return {"di_yun": di_yun(pan),
            "ru_qiu": ru_qiu(pan, cur, build_year, cur_year),
            "he_shi": he_shi(pan),
            "cheng_men": cheng_men(pan, cur),
            "fu_yin": fu_yin(pan),
            "san_ban": san_ban_facts(pan),
            "da_jie": da_jie_facts(pan)}


# ============================================================ 神煞层
def shen_sha(year):
    """流年神煞：太岁、岁破、三煞、年五黄、（可选）月五黄。"""
    gz = year_gz(year)
    zhi = gz[1]
    sha = SAN_SHA[zhi]
    ys = year_star(year)
    ys_pan = fly(ys, shun=True)
    wu_huang_gong = [g for g, s in ys_pan.items() if s == 5][0]
    return {
        "gz": gz, "zhi": zhi,
        "tai_sui": zhi,
        "sui_po": ZHI_LIST[(ZHI_LIST.index(zhi) + 6) % 12],
        "san_sha": sha,
        "year_star": ys,
        "year_pan": {str(k): v for k, v in ys_pan.items()},
        "wu_huang_gong": wu_huang_gong,
        "wu_huang_dir": GONG_DIR[wu_huang_gong],
    }


def month_table(year, month_no):
    gz = year_gz(year)
    ms = month_star(gz[1], month_no)
    return ms, fly(ms, shun=True)


# ============================================================ 输出
def render_text(pan, shens=None, mstar=None):
    L = []
    zuo, xiang, yun = pan["zuo"], pan["xiang"], pan["yun"]
    L.append("=" * 62)
    cy0 = pan.get("cur_yun", yun)
    L.append("%d 运立极　%s山%s向%s" % (
        yun, zuo, xiang, "　（兼向·替卦）" if pan["jian"] else "　（下卦·正向）"))
    if cy0 != yun:
        L.append("当前 %d 运——盘不变，%d 运旺星已退气，旺衰按 %d 运判" % (cy0, yun, cy0))
    L.append("=" * 62)
    L.append("坐山：%s（%s元龙·%s）　向首：%s（%s元龙·%s）" % (
        zuo, pan["zuo_yuan"], "阳" if yang_of(zuo) else "阴",
        xiang, pan["xiang_yuan"], "阳" if yang_of(xiang) else "阴"))
    if pan["zuo_du"] is not None or pan["xiang_du"] is not None:
        seg = []
        if pan["zuo_du"] is not None:
            seg.append("坐 %s°" % pan["zuo_du"])
        if pan["xiang_du"] is not None:
            seg.append("向 %s°" % pan["xiang_du"])
        L.append("度数：%s" % "　".join(seg))
    L.append("入中之数：山星 %d（%s飞）　向星 %d（%s飞）" % (
        pan["shan_in"], "顺" if pan["shan_shun"] else "逆",
        pan["xiang_in"], "顺" if pan["xiang_shun"] else "逆"))
    if pan["ti_note"]:
        L.append("替卦：%s" % "；".join(pan["ti_note"]))
    jd = pan.get("jian_diag") or {}
    for key, label in (("zuo", "坐山"), ("xiang", "向首")):
        d = jd.get(key)
        if not d or d.get("kind") in (None, "未定"):
            continue
        mark = "✓" if d.get("ok") is True else ("✗" if d.get("ok") is False else "·")
        L.append("兼向·%s：%s %s" % (label, mark, d.get("kind")))
        for n in d.get("notes") or []:
            L.append("　　%s" % n)
    L.append("")
    L.append("格局：%s" % pan["pattern"]["key"])
    L.append("　%s" % pan["pattern"]["desc"])
    cy1 = pan.get("cur_yun", yun)
    if cy1 != yun:
        ws_p, why_p = wang_shuai(yun, cy1)
        L.append("　⚠ 格局效力已减：所倚当令星 %d %s 到 %d 运已属「%s」（%s），"
                 "结构在而力减。" % (yun, STAR_COLOR[yun], cy1, ws_p, why_p))
    # 格局细目：地运入囚 / 合十 / 城门 / 伏吟反吟 / 三般与打劫条件
    ex = judge_extra(pan, cy1)
    dy = ex["di_yun"]
    if dy["years"] is None:
        L.append("地运：向星 %d 入中即当运之星，按「五黄入中不论囚」不计年限。" % dy["qiu_yun"])
    else:
        L.append("地运：%d 年（%d 运入囚，%d 运起算跨 %d 运）。%s"
                 % (dy["years"], dy["qiu_yun"], yun, dy["years"] // 20,
                    "现已入囚，气象转衰。" if ex["ru_qiu"]["reached"] else "尚未入囚。"))
    hs = ex["he_shi"]
    if hs["kind"]:
        L.append("合十：%s。%s" % (hs["kind"], hs["note"]))
    cm = ex["cheng_men"]
    if cm["zheng"]:
        z, f = cm["zheng"], cm["fu"]
        L.append("城门：正城门 %s宫%s山（%s）｜副城门 %s宫%s山（%s）。%s"
                 % (z["gong_name"], z["shan"], z["verdict"],
                    f["gong_name"] if f else "—", f["shan"] if f else "—",
                    f["verdict"] if f else "—", cm["note"]))
    fy = ex["fu_yin"]
    fy_hit = [("运盘", fy["yun"]), ("山盘", fy["shan"]), ("向盘", fy["xiang"])]
    if any(v for _, v in fy_hit):
        L.append("伏反吟：%s。" % "；".join("%s%s" % (k, v) for k, v in fy_hit if v))
    sb = ex["san_ban"]
    L.append("三般（仅列数不断局）：入中 %d/%d/%d → 父母属%s；连珠属%s。"
             % (sb["trio"][0], sb["trio"][1], sb["trio"][2],
                "·".join(sb["fumu"]), "·".join(sb["lianzhu"])))
    dj = ex["da_jie"]
    L.append("七星打劫条件：向首%s宫 %s｜双星到向 %s。%s"
             % (dj["xiang_gong_name"], "在离坎" if dj["at_li_kan"] else "不在离坎",
                "是" if dj["shuang_xing_dao_xiang"] else "否", dj["note"]))
    L.append("")
    L.append("　　　　　　　　　【盘面】")
    L.append("　　（每格：山星 · 向星 ／ 下排为运星；山管丁，向管财）")
    L.append("")
    L.append("　　　巽 东南　　　离 正南　　　坤 西南")
    L.append("　　　%2d · %2d　　　%2d · %2d　　　%2d · %2d" % (
        pan["cells"]["4"]["shan"], pan["cells"]["4"]["xiang"],
        pan["cells"]["9"]["shan"], pan["cells"]["9"]["xiang"],
        pan["cells"]["2"]["shan"], pan["cells"]["2"]["xiang"]))
    L.append("　　　　 %d　　　　　 %d　　　　　 %d" % (
        pan["cells"]["4"]["yun"], pan["cells"]["9"]["yun"], pan["cells"]["2"]["yun"]))
    L.append("")
    L.append("　　　震 正东　　　中　宫　　　兑 正西")
    L.append("　　　%2d · %2d　　　%2d · %2d　　　%2d · %2d" % (
        pan["cells"]["3"]["shan"], pan["cells"]["3"]["xiang"],
        pan["cells"]["5"]["shan"], pan["cells"]["5"]["xiang"],
        pan["cells"]["7"]["shan"], pan["cells"]["7"]["xiang"]))
    L.append("　　　　 %d　　　　　 %d　　　　　 %d" % (
        pan["cells"]["3"]["yun"], pan["cells"]["5"]["yun"], pan["cells"]["7"]["yun"]))
    L.append("")
    L.append("　　　艮 东北　　　坎 正北　　　乾 西北")
    L.append("　　　%2d · %2d　　　%2d · %2d　　　%2d · %2d" % (
        pan["cells"]["8"]["shan"], pan["cells"]["8"]["xiang"],
        pan["cells"]["1"]["shan"], pan["cells"]["1"]["xiang"],
        pan["cells"]["6"]["shan"], pan["cells"]["6"]["xiang"]))
    L.append("　　　　 %d　　　　　 %d　　　　　 %d" % (
        pan["cells"]["8"]["yun"], pan["cells"]["1"]["yun"], pan["cells"]["6"]["yun"]))
    L.append("")
    cy = pan.get("cur_yun", yun)
    if cy == yun:
        L.append("各宫旺衰（按 %d 运判）：" % cy)
    else:
        L.append("各宫旺衰（按 %d 运判；此宅立极 %d 运，%d 运旺星已退气）：" % (cy, yun, yun))
    for g in (4, 9, 2, 3, 5, 7, 8, 1, 6):
        c = pan["cells"][str(g)]
        ws_s, _ = wang_shuai(c["shan"], cy)
        ws_x, _ = wang_shuai(c["xiang"], cy)
        L.append("  %s%-2s（%s）山%d[%s]　向%d[%s]　运%d" % (
            c["gong"], "" if g == 5 else "", c["dir"],
            c["shan"], ws_s, c["xiang"], ws_x, c["yun"]))

    if shens:
        L.append("")
        L.append("─" * 62)
        L.append("流年层（%d 年 %s）" % (shens["year"], shens["gz"]))
        L.append("  年紫白：%d 入中（%s）→ 五黄落 %s（%s）" % (
            shens["year_star"], STAR_NAME[shens["year_star"]],
            GONG_NAME[shens["wu_huang_gong"]], shens["wu_huang_dir"]))
        L.append("  太岁在 %s　岁破在 %s　三煞在 %s" % (
            shens["tai_sui"], shens["sui_po"], "".join(shens["san_sha"])))
    if mstar:
        L.append("  月紫白：%d 入中（第 %d 月）" % (mstar[0], mstar[1]))
    return "\n".join(L)


def _check_range(name, val, lo, hi):
    """0 与 None 要分开：0 是非法值，不能被 `or` 偷偷当成「没填」."""
    if val is not None and not lo <= val <= hi:
        raise ValueError("%s 必须在 %d–%d 之间（收到 %r）" % (name, lo, hi, val))


def cmd_pan(a):
    _check_range("--yun", a.yun, 1, 9)
    _check_range("--cur-yun", a.cur_yun, 1, 9)
    _check_range("--month", a.month, 1, 12)
    if a.zuo is not None and a.zuo not in SHAN:
        raise ValueError("坐山必须是二十四山之一：%s" % "".join(SHAN))
    zuo = a.zuo
    if a.du is not None:
        shan, off, jian, jian_shan = shan_by_degree(a.du)
        # --du 给的是「向」的度数时，坐山为其对山
        if a.du_is_xiang:
            xiang_shan = shan
            zuo = opposite(xiang_shan)
            jian = abs((a.du - SHAN_CENTER[xiang_shan] + 180) % 360 - 180) > 4.5
        else:
            zuo = shan
    if not zuo:
        raise ValueError("必须给 --zuo 或 --du")

    yun = a.yun if a.yun is not None else yun_of_year(a.year or datetime.now().year)
    xiang = opposite(zuo)
    jian = a.jian or False
    if a.du is not None and not a.no_auto_jian:
        _, off, j2, _ = shan_by_degree(a.du)
        if a.du_is_xiang:
            center = SHAN_CENTER[xiang]
            jian = abs((a.du - center + 180) % 360 - 180) > 4.5
        else:
            jian = j2

    zuo_du = a.du if (a.du is not None and not a.du_is_xiang) else None
    xiang_du = a.du if (a.du is not None and a.du_is_xiang) else None
    cur_yun = (a.cur_yun if a.cur_yun is not None
               else yun_of_year(a.year or datetime.now().year))
    pan = build_pan(zuo, yun, zuo_du, xiang_du, jian, cur_yun, a.ti_mode)

    shens = None
    mstar = None
    if a.year:
        shens = shen_sha(a.year)
        shens["year"] = a.year
    if a.month:
        mstar = (month_star(year_gz(a.year or datetime.now().year)[1], a.month), a.month)

    if a.json:
        print(json.dumps({"pan": pan, "shen_sha": shens}, ensure_ascii=False, indent=2))
    else:
        print(render_text(pan, shens, mstar))
    return pan


def cmd_year(a):
    if not 1800 <= a.year <= 2200:
        raise ValueError("年份须在 1800–2200 之间（收到 %r）" % a.year)
    s = shen_sha(a.year)
    print("=" * 50)
    print("%d 年　%s　元运 %d（%s%s运）" % (
        a.year, s["gz"], yun_of_year(a.year),
        SAN_YUAN[yun_of_year(a.year)], "一二三四五六七八九"[yun_of_year(a.year) - 1]))
    print("=" * 50)
    print("年紫白：%d 入中（%s）" % (s["year_star"], STAR_NAME[s["year_star"]]))
    print("")
    for row in GRID:
        print("   ".join("%s%d" % (GONG_NAME[g], s["year_pan"][str(g)]) for g in row))
    print("")
    print("五黄落宫：%s（%s）—— 忌动土、忌修造、忌久坐" % (
        GONG_NAME[s["wu_huang_gong"]], s["wu_huang_dir"]))
    print("太岁：%s　岁破：%s　三煞：%s" % (
        s["tai_sui"], s["sui_po"], "".join(s["san_sha"])))
    print("")
    print("流月紫白（正月＝寅月，立春起）：")
    for m in range(1, 13):
        ms = month_star(s["zhi"], m)
        print("  %2d 月　%d 入中（%s）" % (m, ms, STAR_NAME[ms]))


# ============================================================ 流年层：客星与原局
SHENG_WX = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE_WX = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}


def sheng_ke(guest, host):
    """流年星（客）对原局星（主）的五行作用。返回 (关系, 一句解释)。"""
    wg, wh = STAR_WX[guest], STAR_WX[host]
    if wg == wh:
        return "同气", "%s气叠加" % wg
    if SHENG_WX[wg] == wh:
        return "生入", "%s生%s" % (wg, wh)
    if SHENG_WX[wh] == wg:
        return "生出", "%s生%s，主气外泄" % (wh, wg)
    if KE_WX[wg] == wh:
        return "克入", "%s克%s" % (wg, wh)
    return "克出", "%s克%s，主制客而耗力" % (wh, wg)


def liunian_judge(star, ys, yun):
    """单颗原局星受该年流年星影响后的判读。

    返回 (关系, 关系解释, 档, 处置)。
    关键：生克本身无吉凶，要配原局旺衰。同样是「克入」，
    落在旺星上是损吉，落在衰星上是制凶——两者处置相反。
    """
    rel, why = sheng_ke(ys, star)
    ws = wang_shuai(star, yun)[0]
    if ws in ("旺", "生"):
        if rel in ("同气", "生入"):
            return rel, why, "催旺", "本年最宜用此方"
        if rel == "克入":
            return rel, why, "受制", "吉气受制，可用但忌动土"
        if rel == "克出":
            return rel, why, "无碍", "主能制客，不受干扰"
        return rel, why, "耗", "吉气外泄，力减"
    if ws in ("死", "煞"):
        if rel == "同气":
            return rel, why, "加重", "凶气加倍，宜压宜静"
        if rel == "生入":
            return rel, why, "暂解", "一年之助，勿作长计"
        if rel == "克入":
            return rel, why, "反制", "凶星受制，反为略解"
        if rel == "克出":
            return rel, why, "耗", "力不足而强克，自伤"
        return rel, why, "中平", ""
    if rel in ("同气", "生入"):
        return rel, why, "中平", ""
    return rel, why, "中平", ""


def cmd_liunian(a):
    """流年层：把年紫白盘叠到原局上，逐宫给主客生克与处置。"""
    _check_range("--yun", a.yun, 1, 9)
    _check_range("--cur-yun", a.cur_yun, 1, 9)
    if a.zuo is not None and a.zuo not in SHAN:
        raise ValueError("坐山必须是二十四山之一：%s" % "".join(SHAN))
    yun = a.yun if a.yun is not None else yun_of_year(a.year or datetime.now().year)
    zuo = a.zuo
    jian = bool(a.jian)
    if a.du is not None:
        shan, off, j2, _ = shan_by_degree(a.du)
        if a.du_is_xiang:
            zuo = opposite(shan)
            jian = abs((a.du - SHAN_CENTER[shan] + 180) % 360 - 180) > 4.5
        else:
            zuo = shan
            jian = j2
    if not zuo:
        raise ValueError("必须给 --zuo 或 --du")

    cur_yun = a.cur_yun if a.cur_yun is not None else yun_of_year(a.year)
    pan = build_pan(zuo, yun, None, None, jian, cur_yun)
    s = shen_sha(a.year)
    ys = s["year_star"]

    print("=" * 62)
    print("流年层　坐%s 向%s　立极 %d 运　旺衰按 %d 运判%s" % (
        pan["zuo"], pan["xiang"], yun, cur_yun,
        "（兼向替卦）" if pan.get("jian") else ""))
    print("%d %s年　年紫白 %d 入中　五黄落 %s（%s）" % (
        a.year, s["gz"], ys, GONG_NAME[s["wu_huang_gong"]], s["wu_huang_dir"]))
    print("=" * 62)
    print("客＝流年星　主＝原局山/向星　旺衰按当前 %d 运判" % cur_yun)

    agg = {"催旺": [], "受制": [], "耗": [], "无碍": [], "加重": [], "暂解": [], "反制": [], "中平": []}
    wu_huang_gong = s["wu_huang_gong"]

    for row in GRID:
        for g in row:
            c = pan["cells"][str(g)]
            if g == 5:
                continue
            tag = "【%s · %s】" % (c["gong"], c["dir"])
            print("")
            ys_g = s["year_pan"][str(g)]
            print("%s原局 山%d%s · 向%d%s　　流年 %d%s到此" % (
                tag, c["shan"], wang_shuai(c["shan"], yun)[0],
                c["xiang"], wang_shuai(c["xiang"], yun)[0],
                ys_g, STAR_COLOR[ys_g]))
            if g == wu_huang_gong:
                print("   ⚠ 本年五黄到此，不论生克，按煞论：忌动土、忌修造、忌久坐。")
                print("     五黄静则不发，动则发；此宫本年不布置新局，维持原状为上。")
                agg["加重"].append("%s（五黄）" % c["gong"])
                continue
            for who, star in (("山", c["shan"]), ("向", c["xiang"])):
                rel, why, lvl, act = liunian_judge(star, ys_g, cur_yun)
                agg[lvl].append(c["gong"])
                print("   客%d%s → %s%d%s：%s（%s）　%s%s" % (
                    ys_g, STAR_WX[ys_g], who, star, STAR_WX[star],
                    rel, why, lvl, ("·" + act) if act else ""))

    def uniq(seq):
        out = []
        for x in seq:
            if x not in out:
                out.append(x)
        return out

    print("")
    print("=" * 62)
    print("本年可用（催旺）：%s" % ("、".join(uniq(agg["催旺"])) or "无"))
    print("本年宜避（凶气加重）：%s" % ("、".join(uniq(agg["加重"])) or "无"))
    if agg["暂解"]:
        print("可供短期借力（勿作长计）：%s" % "、".join(uniq(agg["暂解"])))
    if agg["反制"]:
        print("凶星反受制（不必再化）：%s" % "、".join(uniq(agg["反制"])))
    print("")
    print("提醒：流年不改格局——原局是什么格，本年还是什么格，流年只添增减。")
    print("　　　流年只论生克，不与原局两星合成组合（组合只用原局山向两星）。")
    return pan


def cmd_shan(a):
    print("%-4s %-8s %-6s %-4s %-6s %-6s" % ("山", "中心度", "范围", "元龙", "阴阳", "卦宫"))
    print("-" * 46)
    for s in SHAN:
        c = SHAN_CENTER[s]
        lo = (c - 7.5) % 360
        hi = (c + 7.5) % 360
        print("%-4s %6.1f°　%5.1f–%-5.1f %-6s %-6s %s%d" % (
            s, c, lo, hi, YUAN_LONG[s] + "元",
            "阳" if yang_of(s) else "阴",
            GONG_NAME[GUA_OF_SHAN[s]], GUA_OF_SHAN[s]))


def cmd_table(a):
    """九运二十四山格局总表（只列下卦）。"""
    print("九运 × 二十四山　下卦格局总表（坐山→对宫为向）")
    print("=" * 74)
    stat = {}
    for yun in range(1, 10):
        line = []
        for zuo in SHAN:
            p = build_pan(zuo, yun)
            k = p["pattern"]["key"]
            stat.setdefault(yun, {}).setdefault(k, []).append(zuo + "/" + p["xiang"])
            line.append("%s%s" % (zuo, {"旺山旺向": "旺", "上山下水": "上",
                                        "双星会坐": "坐", "双星会向": "向",
                                        "平局": "平"}[k]))
        print("%d运　%s" % (yun, " ".join(line)))
    print("")
    print("凡例：旺＝旺山旺向　上＝上山下水　坐＝双星会坐　向＝双星会向　平＝平局")
    print("=" * 74)
    for yun in range(1, 10):
        print("%d运（%d–%d）：" % (yun, *year_range(yun)))
        for k in ("旺山旺向", "上山下水", "双星会坐", "双星会向", "平局"):
            v = stat[yun].get(k, [])
            if v:
                print("  %-6s %d 局：%s" % (k, len(v), "　".join(v)))


# ============================================================ 自检
def selftest():
    ok = 0
    bad = 0

    def chk(name, got, want):
        nonlocal ok, bad
        if got == want:
            ok += 1
            print("  ✓ %s" % name)
        else:
            bad += 1
            print("  ✗ %s\n      期望 %s\n      实得 %s" % (name, want, got))

    print("一、年紫白")
    chk("1984 甲子 = 七赤", year_star(1984), 7)
    chk("2004 甲申 = 五黄", year_star(2004), 5)
    chk("2009 己丑 = 九紫", year_star(2009), 9)
    chk("2024 甲辰 = 三碧", year_star(2024), 3)
    chk("2025 乙巳 = 二黑", year_star(2025), 2)
    chk("2026 丙午 = 一白", year_star(2026), 1)
    chk("1924 甲子 = 四绿", year_star(1924), 4)
    chk("1864 甲子 = 一白", year_star(1864), 1)

    print("二、月紫白")
    chk("2026 午年 正月 = 八白", month_star("午", 1), 8)
    chk("2026 午年 二月 = 七赤", month_star("午", 2), 7)
    chk("2024 辰年 正月 = 五黄", month_star("辰", 1), 5)
    chk("2025 巳年 正月 = 二黑", month_star("巳", 1), 2)

    print("三、度量与山")
    chk("0° = 子（下卦）", shan_by_degree(0)[0], "子")
    chk("0° 非兼向", shan_by_degree(0)[2], False)
    chk("4° 仍下卦", shan_by_degree(4)[2], False)
    chk("6° 子山兼癸", (shan_by_degree(6)[0], shan_by_degree(6)[2],
                         shan_by_degree(6)[3]), ("子", True, "癸"))
    chk("354° 子山兼壬", (shan_by_degree(354)[0], shan_by_degree(354)[3]), ("子", "壬"))
    chk("180° = 午", shan_by_degree(180)[0], "午")
    chk("195° = 丁", shan_by_degree(195)[0], "丁")
    chk("339° = 壬", shan_by_degree(339)[0], "壬")

    print("四、对宫")
    chk("子→午", opposite("子"), "午")
    chk("壬→丙", opposite("壬"), "丙")
    chk("子→午（同元龙）", YUAN_LONG["子"], YUAN_LONG[opposite("子")])

    print("五、已知盘面复算")
    # 七运卯山酉向（下卦）：山星5逆飞、向星9逆飞
    # 已知盘面（山|向）：巽61 离15 坤83 / 震72 中59 兑37 / 艮26 坎94 乾48
    p = build_pan("卯", 7)
    want = {4: (6, 1), 9: (1, 5), 2: (8, 3), 3: (7, 2),
            5: (5, 9), 7: (3, 7), 8: (2, 6), 1: (9, 4), 6: (4, 8)}
    got = {g: (p["cells"][str(g)]["shan"], p["cells"][str(g)]["xiang"]) for g in range(1, 10)}
    chk("七运卯山酉向 全盘山向星", got, want)
    chk("七运卯山酉向 山星逆飞", p["shan_shun"], False)
    chk("七运卯山酉向 向星逆飞", p["xiang_shun"], False)
    chk("七运卯山酉向 旺山旺向", p["pattern"]["key"], "旺山旺向")

    # 八运壬山丙向：运盘 巽7 离3 坤5 / 震6 中8 兑1 / 艮2 坎4 乾9
    p = build_pan("壬", 8)
    chk("八运壬山丙向 运盘", {g: p["cells"][str(g)]["yun"] for g in (4, 9, 2, 3, 5, 7, 8, 1, 6)},
        {4: 7, 9: 3, 2: 5, 3: 6, 5: 8, 7: 1, 8: 2, 1: 4, 6: 9})
    chk("八运壬山丙向 山星入中4逆飞", (p["shan_in"], p["shan_shun"]), (4, False))
    chk("八运壬山丙向 向星入中3顺飞", (p["xiang_in"], p["xiang_shun"]), (3, True))

    # 九运：子山午向＝双星会坐，午山子向＝双星会向
    chk("九运子山午向 = 双星会坐", build_pan("子", 9)["pattern"]["key"], "双星会坐")
    chk("九运午山子向 = 双星会向", build_pan("午", 9)["pattern"]["key"], "双星会向")
    chk("九运卯山酉向 = 双星会坐", build_pan("卯", 9)["pattern"]["key"], "双星会坐")
    chk("九运酉山卯向 = 双星会向", build_pan("酉", 9)["pattern"]["key"], "双星会向")

    print("六、九运与一运无旺山旺向")
    for yun in (1, 9):
        cnt = [build_pan(z, yun)["pattern"]["key"] for z in SHAN].count("旺山旺向")
        chk("%d运 旺山旺向局数 = 0" % yun, cnt, 0)

    print("七、替卦")
    # 八运子山午向兼壬丙：山星4→6（巽替），顺飞；向星3→2（卯替），逆飞
    p = build_pan("子", 8, jian=True)
    chk("八运子山午向兼 山星替6顺飞", (p["shan_in"], p["shan_shun"]), (6, True))
    chk("八运子山午向兼 向星替2逆飞", (p["xiang_in"], p["xiang_shun"]), (2, False))

    # 兼向三闸：48 种兼法里只有 16 种过闸（每宫只有地元↔天元互兼可用）
    ok_pairs = []
    for _i, _s in enumerate(SHAN):
        for _d in (1, -1):
            _js = SHAN[(_i + _d) % 24]
            if jian_diag(_s, _js)["ok"]:
                ok_pairs.append(_s + _js)
    chk("48 种兼法中可用者 = 16", len(ok_pairs), 16)
    _pairs8 = [("壬", "子"), ("丑", "艮"), ("甲", "卯"), ("辰", "巽"),
               ("丙", "午"), ("未", "坤"), ("庚", "酉"), ("戌", "乾")]
    chk("可用兼法＝同宫地元兼天元（正反各一）", sorted(ok_pairs),
        sorted([a + b for _pa, _pb in _pairs8
                for a, b in ((_pa, _pb), (_pb, _pa))]))
    chk("子兼壬 可用", jian_diag("子", "壬")["ok"], True)
    chk("子兼癸 阴阳差错", jian_diag("子", "癸")["cha"], True)
    chk("癸兼丑 出卦", jian_diag("癸", "丑")["chu"], True)
    chk("人元八山无一可兼",
        all(not jian_diag(s, SHAN[(SHAN.index(s) + d) % 24])["ok"]
            for s in "寅申巳亥乙辛丁癸" for d in (1, -1)), True)
    chk("偏差 7.2° 判空亡", jian_diag("子", "", 7.2)["kong"], True)
    chk("偏差 4.6° 判差错（兼癸）", build_pan("子", 8, 4.6, None)["jian_diag"]["zuo"]["kind"],
        "差错")
    chk("偏差 4.4° 仍属下卦", build_pan("子", 8, 4.4, None)["jian"], False)
    # 四档必须真驱动排盘，不只是标签：同 3.5°，严派起替卦、宽派仍下卦。
    # 这条是 v1.1.1 的回归锚——曾经 pan_tu 只改标签不改盘，报告写「严 3°」实际按 4.5° 算。
    chk("严派 3.5° 起替卦", build_pan("子", 9, 3.5, None, False, 9, "strict")["jian"], True)
    chk("宽派 3.5° 仍下卦", build_pan("子", 9, 3.5, None, False, 9, "loose")["jian"], False)
    chk("严派 3.5° 兼向诊断同档（不得说下卦）",
        build_pan("子", 9, 3.5, None, False, 9, "strict")["jian_diag"]["zuo"]["kind"], "差错")

    print("八、神煞")
    s = shen_sha(2026)
    chk("2026 年干支", s["gz"], "丙午")
    chk("2026 太岁在午", s["tai_sui"], "午")
    chk("2026 岁破在子", s["sui_po"], "子")
    chk("2026 三煞（寅午戌煞北）", s["san_sha"], ["亥", "子", "丑"])
    chk("2026 五黄落离（正南）", s["wu_huang_gong"], 9)

    print("七、流年层主客生克")
    # 五行生克：客对主
    chk("6金 对 1水 = 生入", sheng_ke(6, 1)[0], "生入")
    chk("1水 对 6金 = 生出", sheng_ke(1, 6)[0], "生出")
    chk("9火 对 6金 = 克入", sheng_ke(9, 6)[0], "克入")
    chk("6金 对 9火 = 克出", sheng_ke(6, 9)[0], "克出")
    chk("3木 对 4木 = 同气", sheng_ke(3, 4)[0], "同气")
    # 同步：同五行必须同气，九星五行表不能有单数格
    chk("同五行判同气", all(sheng_ke(a, b)[0] == "同气"
                            for a in range(1, 10) for b in range(1, 10)
                            if STAR_WX[a] == STAR_WX[b]), True)
    # 克入两向：落旺星为「受制」，落煞星为「反制」——不可一律断凶
    chk("九运 客9火 克 旺9火? 同气", liunian_judge(9, 9, 9)[2], "催旺")
    chk("九运 客4木 克 煞2土 = 反制", liunian_judge(2, 4, 9)[2], "反制")
    chk("九运 客9火 克 死6金 = 反制", liunian_judge(6, 9, 9)[2], "反制")
    chk("九运 客7金 生 生1水 = 催旺", liunian_judge(1, 7, 9)[2], "催旺")
    chk("九运 客8土 同气 煞2土 = 加重", liunian_judge(2, 8, 9)[2], "加重")
    chk("九运 客6金 克出 旺9火 = 无碍", liunian_judge(9, 6, 9)[2], "无碍")
    # 五档之外不得出现空档
    chk("档位取值合法", all(liunian_judge(b, a, y)[2] in
                            ("催旺", "受制", "耗", "无碍", "加重", "暂解", "反制", "中平")
                            for a in range(1, 10) for b in range(1, 10) for y in range(1, 10)), True)

    print("八、旺衰基准（盘用立极运、旺衰用当前运）")
    chk("八白在八运为旺", wang_shuai(8, 8)[0], "旺")
    chk("八白在九运为退气", wang_shuai(8, 9)[0], "退")
    chk("九紫在八运为生气", wang_shuai(9, 8)[0], "生")
    chk("九紫在九运为当令", wang_shuai(9, 9)[0], "旺")
    chk("七赤在九运为衰", wang_shuai(7, 9)[0], "衰")
    p8 = build_pan("子", 8, cur_yun=9)
    chk("八运子山午向：格局仍按立极八运判", p8["pattern"]["key"], "双星会向")
    chk("同上：离宫八白在九运判退", wang_shuai(p8["cells"]["9"]["shan"], p8["cur_yun"])[0], "退")

    print("")
    print("=" * 46)
    print("通过 %d　失败 %d" % (ok, bad))
    return 0 if bad == 0 else 1


# ============================================================ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(prog="xuankong", description="玄空飞星排盘引擎")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pp = sub.add_parser("pan", help="排一张宅命盘")
    pp.add_argument("--zuo", help="坐山，如 子")
    pp.add_argument("--du", type=float, help="度数（默认按坐山度；配合 --du-is-xiang 则按向首度）")
    pp.add_argument("--du-is-xiang", action="store_true", help="--du 给的是向首度数")
    pp.add_argument("--yun", type=int, help="立极元运 1-9（缺省按 --year 或今年推）")
    pp.add_argument("--year", type=int, help="流年（用于年紫白与神煞）")
    pp.add_argument("--month", type=int, help="流月 1-12（正月＝寅月）")
    pp.add_argument("--jian", action="store_true", help="强制按兼向替卦起盘")
    pp.add_argument("--no-auto-jian", action="store_true", help="不按度数自动判兼向")
    pp.add_argument("--ti-mode", choices=["loose", "strict", "xiagua", "tigua"],
                    help="替卦判定档位：宽 4.5°／严 3°／强制下卦／强制替卦。"
                         "给了就覆盖 --jian 与自动判，命令行与报告口径必须同一个档位")
    pp.add_argument("--cur-yun", type=int, help="当前元运 1-9（判旺衰用，缺省按 --year 或今年推）")
    pp.add_argument("--json", action="store_true", help="输出 JSON")
    pp.set_defaults(func=cmd_pan)

    py = sub.add_parser("year", help="看某年紫白盘与神煞")
    py.add_argument("year", type=int)
    py.set_defaults(func=cmd_year)

    pl = sub.add_parser("liunian", help="流年层：年星叠原局，逐宫论主客生克")
    pl.add_argument("--zuo", help="坐山，如 子")
    pl.add_argument("--du", type=float, help="度数")
    pl.add_argument("--du-is-xiang", action="store_true", help="--du 给的是向首度数")
    pl.add_argument("--yun", type=int, help="立极元运 1-9")
    pl.add_argument("--year", type=int, help="流年（缺省今年）")
    pl.add_argument("--jian", action="store_true", help="强制按兼向替卦起盘")
    pl.add_argument("--cur-yun", type=int, help="当前元运 1-9（判旺衰用，缺省按 --year 推）")
    pl.set_defaults(func=cmd_liunian)

    ps = sub.add_parser("shan", help="二十四山度数表")
    ps.set_defaults(func=cmd_shan)

    pt = sub.add_parser("table", help="九运二十四山格局总表")
    pt.set_defaults(func=cmd_table)

    pst = sub.add_parser("selftest", help="引擎自检")
    pst.set_defaults(func=lambda a: sys.exit(selftest()))

    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("错误：%s" % e, file=sys.stderr)
        sys.exit(1)
