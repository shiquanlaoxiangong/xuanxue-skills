#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""二数合节判定：起例《阴阳二数随月令消息论》《天数多寡论》《地数多寡》。

三块数据各司其职：
  1. 月令卦（12 消息卦）——按月定，给「阳宜／阴宜」的定性方向；
  2. 三等数与时损益——按节气定，给「此刻阳数／阴数应处哪一档」；
  3. 数格（至弱／不足／则／得中／太过）与诸格（孤阳不耦等）——按天数 25、地数 30
     为则，判数的绝对档位。

合节 = 第 3 块的实得档，与第 2 块的应处档相符。第 1 块只作方向校，不作硬判。

用法：
  python hejie.py --num 34 36 --month 7 --term 立秋
  python hejie.py --time "YYYY-MM-DD HH:MM" --sex 女
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")

with io.open(os.path.join(DATA, "qili_shuge.json"), encoding="utf-8") as f:
    SHUGE = json.load(f)
with io.open(os.path.join(DATA, "qili_xiaoxi.json"), encoding="utf-8") as f:
    XIAOXI = json.load(f)

ZE = SHUGE["则"]                       # {'天数':25,'地数':30}
XIAOXI_BY_MONTH = {g["月"]: g for g in XIAOXI["月令卦"]}

# 24 节气按「自冬至起」的相位排：冬至=0, 小寒=1 …… 大雪=23
TERMS = ["冬至", "小寒", "大寒", "立春", "雨水", "惊蛰", "春分", "清明", "谷雨",
         "立夏", "小满", "芒种", "夏至", "小暑", "大暑", "立秋", "处暑", "白露",
         "秋分", "寒露", "霜降", "立冬", "小雪", "大雪"]

# 三等数与时损益（data/qili_xiaoxi.json：三等数与时损益），此处转为相位区间
# 阳数：不及 冬至后–雨水前；得中 立春后–春分前；太过 清明后–小满前
# 阴数：不及 夏至后–处暑前；得中 立秋后–秋分前；太过 寒露后–小雪前
DUAN = {
    "阳": [("不及", ["冬至", "小寒", "大寒", "立春"]),
           ("得中", ["立春", "雨水", "惊蛰"]),
           ("太过", ["清明", "谷雨", "立夏"])],
    "阴": [("不及", ["夏至", "小暑", "大暑", "立秋"]),
           ("得中", ["立秋", "处暑", "白露"]),
           ("太过", ["寒露", "霜降", "立冬"])],
}

# 数档 → 多寡轴。-2 太弱 … 0 则数 … +2 太过
AXIS = {"至弱": -2, "不足": -1, "则": 0, "得中": 1, "太过": 2, "表外": None}


def dang(v, base):
    """判绝对档。天数以 25 为则，地数以 30 为则。区间依 qili_shuge.json 的「档」。"""
    if v < 0:
        return "表外"
    for d in SHUGE["档"]:
        if d["系"] == ("天" if base == ZE["天数"] else "地"):
            lo, hi = d["得"]
            if lo <= v <= hi:
                return d["名"]
    return "表外"


def ge(tian, di):
    """判诸格（孤阳不耦等）。条件见 qili_shuge.json「格」。"""
    out = []
    if 26 <= tian <= 40 and tian % 2 == 0 and di == 30:
        out.append("孤阳不耦")
    if tian in (31, 41, 51) and di == 30:
        out.append("孤阳自耦")
    if 4 <= tian <= 24 and di == 30:
        out.append("阳偏（有阴无阳）")
    if tian in (30, 40, 50) and di <= 30:
        out.append("以强伏弱")
    if 32 <= di <= 60 and di % 2 == 0 and tian == 25:
        out.append("孤阴背阳")
    if tian == 25 and 40 <= di <= 60 and di % 2 == 1:
        out.append("孤阴向阳")
    if 18 <= di <= 28 and tian == 25:
        out.append("阴偏（有阳无阴）")
    if 30 <= di <= 60 and tian <= 24:
        out.append("以弱敌强")
    if tian == 25 and di == 30:
        out.append("安和自宁")
    if tian < 25 and di < 30:
        out.append("天地俱羸")
    return out


def yingchu(term, kind):
    """某一节气下，阳数／阴数「应处」哪一档。返回 (档列表, 是否落重叠带)。"""
    hit = [d for d, terms in DUAN[kind] if term in terms]
    return hit


SHOULD_AXIS = {"不及": -1, "得中": 0, "太过": 1}


def _one(a, s):
    """单个应处档的比对。a 为实得多寡轴，s 为应处轴。"""
    if s == -1:
        if a <= -1:
            return True, "合节（气未至而数未盈）"
        if a == 0:
            return None, "略过（则数而时当不及）"
        return False, "过（时当不及而数已盈）"
    if s == 0:
        if a == -2:
            return False, "太弱（时当得中而数至弱）"
        if a == 2:
            return False, "太过（时当得中而数亢）"
        return True, "合节（得中之候，数不偏胜）"
    if s == 1:
        if a == 2:
            return True, "合节（气已壮而数从之）"
        if a == 1:
            return None, "略欠（时当太过而仅得中）"
        return False, "不及（时当壮而数反弱）"
    return None, "无从判定"


def hejie(actual, should):
    """实得档 vs 应处档。actual 为数格档名，should 为应处档列表（不及／得中／太过）。

    落两档重叠带（立春—雨水、立秋—处暑）时取对实得最有利的一档，不硬判。"""
    a = AXIS.get(actual)
    if a is None or not should:
        return None, "无从判定"
    res = [_one(a, SHOULD_AXIS[x]) for x in should]
    for ok, why in res:
        if ok is True:
            return True, why
    for ok, why in res:
        if ok is None:
            return None, why
    return res[0]


def term_of(dt):
    """由 datetime 取「上一节气」名（含当日）。"""
    from lunar_python import Solar
    s = Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, 0)
    l = s.getLunar()
    jq = l.getPrevJieQi(True)
    return jq.getName(), l.getMonth()


DIR_RULES = [
    (("不可太多", "不宜多", "不可多"), "宜少"),
    (("虽多不为太过", "不为太过", "虽多"), "可多"),
    (("不可不足", "不宜少", "不可太少"), "宜足"),
    (("须多盛", "须当隆盛", "多盛", "不应不足"), "宜盛"),
]


def dir_hint(m, tian, di):
    """按月令卦的「阳宜／阴宜」作定性方向校。只提示偏多偏少，不参与合节硬判。"""
    out = []
    pairs = (("阳数", m["阳宜"], tian, ZE["天数"]), ("阴数", m["阴宜"], di, ZE["地数"]))
    for label, txt, val, base in pairs:
        if not txt or txt == "—":
            continue
        want = None
        for keys, w in DIR_RULES:
            if any(k in txt for k in keys):
                want = w
                break
        if want is None:
            continue
        if want == "宜少" and val > base:
            out.append("　⚠ %s %d 多于则数 %d，而%s卦「%s」——按方向偏多"
                       % (label, val, base, m["卦"], txt))
        elif want == "宜足" and val < base:
            out.append("　⚠ %s %d 少于则数 %d，而%s卦「%s」——按方向不足"
                       % (label, val, base, m["卦"], txt))
        elif want == "宜盛" and val <= base:
            out.append("　⚠ %s %d 未过则数 %d，而%s卦「%s」——按方向未盛"
                       % (label, val, base, m["卦"], txt))
        elif want == "可多" and val < base:
            out.append("　· %s %d 少于则数 %d，而%s卦「%s」——此月不忌多，仍以得中为贵"
                       % (label, val, base, m["卦"], txt))
    return out


def report(tian, di, month=None, term=None, sex=None, extra=None):
    print("=" * 60)
    print("二数合节判定　天数 %d（则 25）／地数 %d（则 30）" % (tian, di))
    dt_, dd_ = dang(tian, ZE["天数"]), dang(di, ZE["地数"])
    print("  天数档：%s" % dt_)
    print("  地数档：%s" % dd_)
    g = ge(tian, di)
    print("  诸格：%s" % ("、".join(g) if g else "无（不入专格）"))

    print("-" * 60)
    if month:
        m = XIAOXI_BY_MONTH.get(month % 12 if month != 12 else 12)
        if m:
            print("月令卦（农历 %d 月）：%s（%s）" % (month, m["卦"], m["节"]))
            print("  阳宜：%s｜阴宜：%s" % (m["阳宜"], m["阴宜"]))
            print("  数判：%s" % m["数判"])
            print("  忌：%s" % m["忌"])
            for line in dir_hint(m, tian, di):
                print(line)
        else:
            print("月令卦：农历 %d 月无对应消息卦" % month)

    if term:
        print("-" * 60)
        print("节气：%s" % term)
        for kind, val, name in (("阳", tian, "天数"), ("阴", di, "地数")):
            should = yingchu(term, kind)
            act = dt_ if kind == "阳" else dd_
            if not should:
                print("  %s：三等数表不覆盖此段（表内只给阳数冬至—小满、阴数夏至—小雪"
                      "的应处档），此处只能依月令卦的方向判，无量化档" % name)
                continue
            ok, why = hejie(act, should)
            flag = {True: "✓", False: "✗", None: "—"}[ok]
            multi = "（两档重叠）" if len(should) > 1 else ""
            print("  %s：应处「%s」%s，实得「%s」　%s %s"
                  % (name, "／".join(should), multi, act, flag, why))
            if len(should) > 1:
                seg = ("立春—雨水（「不及」止雨水前、「得中」起立春后）" if kind == "阳"
                       else "立秋—处暑（「不及」止处暑前、「得中」起立秋后）")
                print("　　　※ %s 段两档重叠，系原文疏漏，此判取对实得有利者，不作定论" % seg)

    if extra:
        print("-" * 60)
        for line in extra:
            print(line)
    print("=" * 60)
    return dt_, dd_, g


def main(argv):
    def opt(k, n=1):
        if k in argv:
            i = argv.index(k)
            return argv[i + 1:i + 1 + n]
        return None

    nums = opt("--num", 2)
    if nums:
        tian, di = int(nums[0]), int(nums[1])
        month = opt("--month")
        term = opt("--term")
        report(tian, di, int(month[0]) if month else None,
               term[0] if term else None)
        return 0

    t = opt("--time")
    if t:
        import datetime as _dt
        raw = t[0]
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                dtm = _dt.datetime.strptime(raw, fmt)
                break
            except ValueError:
                dtm = None
        if dtm is None:
            print("日期格式须为 YYYY-MM-DD 或 YYYY-MM-DD HH:MM")
            return 2
        term, lm = term_of(dtm)
        # 借 panqi 排盘取天数、地数
        sys.path.insert(0, HERE)
        import panqi
        from lunar_python import Solar
        s = Solar.fromYmdHms(dtm.year, dtm.month, dtm.day, dtm.hour, dtm.minute, 0)
        ec = s.getLunar().getEightChar()
        bz = [ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()]
        sex = (opt("--sex") or ["男"])[0]
        r = panqi.cast(bz, sex, ec.getTime()[1])
        print("四柱：%s　%s" % (" ".join(bz), sex))
        report(r["tian"], r["di"], abs(lm), term, sex)
        return 0

    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
