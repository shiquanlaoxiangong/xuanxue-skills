#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""韵母五音方案 · 可行性核算

回答一个问题：把汉字按「韵母主元音」分成五类，实际分布是什么样？

统计口径
- 字表：GB2312 一级汉字（3755 字，即最常用的一批；字典已扩至 6763，本分析未重跑）
- 读音：普通话，pypinyin 取韵母（不计声调）
- 韵腹：取该韵母的主元音（开口度最大者），见 YUNFU

依赖：pypinyin
  pip install pypinyin
"""

import sys
from collections import Counter

try:
    from pypinyin import lazy_pinyin, Style
except ImportError:  # 允许其他模块只 import 本文件的映射表
    lazy_pinyin = None
    Style = None

# 韵母 → 韵腹（主元音）。按拼音方案的字面，不按实际音值。
YUNFU = {
    # 单韵母
    "a": "a", "o": "o", "e": "e", "ê": "e", "i": "i", "u": "u", "ü": "ü",
    "er": "er", "-i": "i",
    # 复韵母
    "ai": "a", "ei": "e", "ao": "a", "ou": "o",
    "ia": "a", "ie": "e", "iao": "a", "iou": "o", "iu": "o",
    "ua": "a", "uo": "o", "uai": "a", "uei": "e", "ui": "e", "üe": "e",
    # 鼻韵母
    "an": "a", "en": "e", "ang": "a", "eng": "e", "ong": "u",
    "ian": "a", "in": "i", "iang": "a", "ing": "i",
    "uan": "a", "uen": "e", "un": "e", "uang": "a", "ueng": "e",
    "iong": "u", "ün": "ü",
    # pypinyin 把 ü 系写成 v 系
    "v": "ü", "ve": "e", "van": "a", "vn": "ü",
}

# 声母 → 五音（张炎《词源》：《五方元音》）
SHENGMU = {
    "b": "羽", "p": "羽", "m": "羽", "f": "羽",
    "d": "徵", "t": "徵", "n": "徵", "l": "徵",
    "j": "角", "q": "角", "x": "角",
    "z": "商", "c": "商", "s": "商", "zh": "商", "ch": "商", "sh": "商", "r": "商",
    "g": "宫", "k": "宫", "h": "宫",
}

# 用户的映射：o→宫, a→商, e→角, i→徵, u→羽
USER_MAP = {"o": "宫", "a": "商", "e": "角", "i": "徵", "u": "羽"}

# 备选映射：舌位由前高到后高，对应五行相生 木→火→土→金→水
ALT_MAP = {"i": "角", "ü": "角", "e": "徵", "a": "宫", "o": "商", "u": "羽"}

WUXING_OF = {"宫": "土", "商": "金", "角": "木", "徵": "火", "羽": "水"}


def gb2312_level1():
    """GB2312 一级汉字：区位 16-55，位 1-94"""
    out = []
    for q in range(16, 56):
        for w in range(1, 95):
            try:
                ch = bytes([q + 0xA0, w + 0xA0]).decode("gb2312")
            except UnicodeDecodeError:
                continue
            out.append(ch)
    return out


def finals(ch):
    r = lazy_pinyin(ch, style=Style.FINALS, errors="ignore")
    return r[0] if r else ""


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if lazy_pinyin is None:
        sys.exit("需要 pypinyin：pip install pypinyin")

    chars = gb2312_level1()
    print(f"字表：GB2312 一级汉字 {len(chars)} 字\n")

    yunmu_cnt = Counter()
    no_final = []
    for ch in chars:
        f = finals(ch)
        if not f:
            no_final.append(ch)
            continue
        yunmu_cnt[f] += 1

    print(f"【一】韵母种类：实测 {len(yunmu_cnt)} 种\n")

    # 韵母按韵腹分组
    groups = {}
    unmapped = Counter()
    for y, c in yunmu_cnt.items():
        fu = YUNFU.get(y)
        if fu is None:
            unmapped[y] += c
        else:
            groups.setdefault(fu, Counter())[y] = c

    print("【二】按韵腹归组后，五类的字数与占比\n")
    total = sum(yunmu_cnt.values())
    rows = []
    for fu in ("a", "e", "i", "o", "u", "ü", "er"):
        c = sum(groups.get(fu, {}).values())
        rows.append((fu, c))
    rows.sort(key=lambda x: -x[1])
    print(f"{'韵腹':<6}{'字数':>7}{'占比':>9}   {'分布'}")
    print("-" * 70)
    for fu, c in rows:
        bar = "▇" * int(c / total * 200)
        note = "（无处安放）" if fu in ("ü", "er") else ""
        print(f"{fu:<6}{c:>7}{c/total:>8.1%}   {bar} {note}")
    print("-" * 70)
    print(f"{'合计':<6}{total:>7}")
    if unmapped:
        print(f"\n未归类韵母：{dict(unmapped)}")

    # 用户方案
    print("\n【三】按你的映射（o宫 a商 e角 i徵 u羽）\n")
    mapped = 0
    cnt_u = Counter()
    for fu, c in rows:
        q = USER_MAP.get(fu)
        if q:
            cnt_u[q] += c
            mapped += c
    print(f"{'五音':<6}{'五行':<6}{'字数':>7}{'占比':>9}   分布")
    print("-" * 70)
    for q in ("宫", "商", "角", "徵", "羽"):
        c = cnt_u.get(q, 0)
        print(f"{q:<6}{WUXING_OF[q]:<6}{c:>7}{c/total:>8.1%}   {'▇' * int(c/total*200)}")
    print("-" * 70)
    print(f"可归类 {mapped}/{total} = {mapped/total:.1%}，"
          f"无处安放 {total-mapped} = {(total-mapped)/total:.1%}")

    # 备选映射
    print("\n【四】按备选映射（i角 e徵 a宫 o商 u羽，舌位单调 + 五行相生）\n")
    cnt_a = Counter()
    mapped_a = 0
    for fu, c in rows:
        q = ALT_MAP.get(fu)
        if q:
            cnt_a[q] += c
            mapped_a += c
    print(f"{'五音':<6}{'五行':<6}{'字数':>7}{'占比':>9}   分布")
    print("-" * 70)
    for q in ("角", "徵", "宫", "商", "羽"):
        c = cnt_a.get(q, 0)
        print(f"{q:<6}{WUXING_OF[q]:<6}{c:>7}{c/total:>8.1%}   {'▇' * int(c/total*200)}")
    print("-" * 70)
    print(f"可归类 {mapped_a}/{total} = {mapped_a/total:.1%}")

    # 声母法对照
    print("\n【五】对照：传统声母五音的分布\n")
    sm_cnt = Counter()
    ling = 0
    for ch in chars:
        ini = lazy_pinyin(ch, style=Style.INITIALS, errors="ignore")
        ini = ini[0] if ini else ""
        if not ini:
            ling += 1
            continue
        q = SHENGMU.get(ini)
        sm_cnt[q if q else "?"] += 1
    print(f"{'五音':<6}{'五行':<6}{'字数':>7}{'占比':>9}   分布")
    print("-" * 70)
    for q in ("宫", "商", "角", "徵", "羽"):
        c = sm_cnt.get(q, 0)
        print(f"{q:<6}{WUXING_OF[q]:<6}{c:>7}{c/total:>8.1%}   {'▇' * int(c/total*200)}")
    print("-" * 70)
    print(f"零声母（无解）：{ling} 字 = {ling/total:.1%}")

    # 均衡度对比
    print("\n【六】均衡度对比（五类中最大类 ÷ 最小组）\n")
    def ratio(cnt, keys):
        vals = [cnt.get(k, 0) for k in keys]
        vals = [v for v in vals if v > 0]
        return max(vals) / min(vals) if vals else float("inf")
    r_u = ratio(cnt_u, ("宫", "商", "角", "徵", "羽"))
    r_a = ratio(cnt_a, ("宫", "商", "角", "徵", "羽"))
    r_s = ratio(sm_cnt, ("宫", "商", "角", "徵", "羽"))
    print(f"  你的元音映射：{r_u:.1f} 倍")
    print(f"  备选元音映射：{r_a:.1f} 倍")
    print(f"  传统声母法　：{r_s:.1f} 倍")
    print("\n  → 倍数越小越均衡。元音法的偏斜是汉语韵母分布本身决定的，换映射只能挪动大头，不能消掉。")

    # 单韵母字占比（检验「每个字大概只有一个元音」）
    print("\n【七】检验「每个字大概只有一个元音」\n")
    dan = sum(c for y, c in yunmu_cnt.items()
              if y in ("a", "o", "e", "i", "u", "ü", "er", "ê"))
    print(f"单韵母字：{dan} / {total} = {dan/total:.1%}")
    print(f"含复韵母或鼻韵母的字：{total-dan} / {total} = {(total-dan)/total:.1%}")
    print("\n→ 绝大多数常用字的韵母不是单个元音，必须定义「取韵腹」的规则。")

    # 最常见韵母
    print("\n【八】最高频韵母 Top15\n")
    for y, c in yunmu_cnt.most_common(15):
        fu = YUNFU.get(y, "?")
        print(f"  {y:<6}{c:>5}  韵腹={fu}")

    if no_final:
        print(f"\n无拼音的字：{len(no_final)} 个（{''.join(no_final[:20])}…）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
