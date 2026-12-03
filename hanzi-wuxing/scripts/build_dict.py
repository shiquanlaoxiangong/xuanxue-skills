# -*- coding: utf-8 -*-
"""
常用汉字五行属性查询 —— 构建脚本
=========================
数据源（唯一，可复核）：
  Unihan Database（Unicode 18.0，unicode.org）
    kTotalStrokes  现代总笔画（简/繁各自）
    kRSUnicode     康熙部首号 + 剩余笔画  → 反推康熙笔画
    kMandarin      普通话读音
  GB2312 全字库     6763 字（一级 3755 常用 + 二级 3008，字典的收录范围）
  OpenCC           简 → 繁
  pypinyin         读音（带声调，备用）

判定顺序（用户定义的规则）：
  规则零之一 数字字：一–十 按河图数（bushou214.HETU，《尚书大传·五行传》）。
          字义即数目、无物象可指，唯一依据是「数」；优先于形法（否则「四」会走囗部判土）。
          只管这十个字本身，百千万不在河图定义域。
  规则零  符号字：干支与生肖字按符号属性判（bushou214.ZHIDI / TIANGAN / SHENGXIAO），
          优先于形法。干支 22 字；生肖 12 字（鸡例外，从飞鸟判火）。
          部名即符号的十个部也随之改判（见 bushou214 文件头作用域 A）。
  规则零附 酉部液体例外：酉部判金，但指称液体的字判水（yifa.LIQUID，8 字）
  规则一  形法：部首 → 五行（bushou214.py）
          取用部双轨：康熙部首（形符）优先；康熙部无物象时，按简体字形自己的
          现代部首补位（钦：康熙归欠部无物象 → 简体归钅部 → 金），标「现代补位」。
  规则二  义法：部首无物象时，按字义的物象归属（yifa.py）
  规则三  音法：形义皆无解时，按韵腹舌位（yunmu_analysis.ALT_MAP）

输出：
  assets/data/常用汉字五行属性查询.tsv   全字段表格
  assets/data/常用汉字五行属性查询.json  同内容 JSON（供查询脚本/网页用）
  assets/data/构建报告.md        覆盖率与分布，含未定字清单
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UNIHAN_DIR = os.path.join(ROOT, "assets", "unihan")
DATA_DIR = os.path.join(ROOT, "assets", "data")

sys.path.insert(0, HERE)
from bushou214 import (RADICAL_BY_NO, XING_BY_NO, WHY_BY_NO, describe,  # noqa: E402
                       NO_BY_RADICAL, ZHIDI, TIANGAN, SHENGXIAO, FUHAOBU,
                       FENLEIBU, CHONG, CHONG_WHY, SHUANG_FIX,
                       MAIN_OVERRIDE, HETU, HETU_EXTRA, HETU_EXTRA_WHY)
from yifa import (YIFA, YIFA_MULTI, CONFLICT, PLACEHOLDER, LIQUID,  # noqa: E402
                  PEISHU)
from yifa_benbao import YIFA_BENBAO, REFUSE_WHY, REFUSE_GROUPS  # noqa: E402
from yifa_ext import YIFA_EXT, STILL_REFUSED  # noqa: E402
from bushou214 import BUSHOU  # noqa: E402

# 康熙正字就是本字，不许走 s2t 的。OpenCC 的「一简对多繁」会挑到语义不同的那个字：
#   丑→醜（丑是地支，不是丑陋）   干→幹（干戈、天干，不是幹事）
#   后→後（皇后，不是前後）       里→裏（乡里，不是裏外）
#   云→雲（云说，雲才是云气）     余→餘（第一人称，不是剩餘）
#   采→採（采是本字，採是后起）   台→臺（台是正字之一）
# 这几字的共同点：简体写法本身就是《康熙字典》的独立字头，s2t 换掉之后
# 部首、笔画、连带五行全都跟着错（丑 4 画被算成 17 画、里 里部被算成衣部）。
SELF_FORM = set("丑干后里云余采台")

WUXING = ["木", "火", "土", "金", "水"]

# 转判档位的中文名（yifa_ext 第 2 项）
# 按使用者 2026-10-26 裁定保持「拒判」的部（其余原拒判字改标「音法代理」）：
# 歹部所指为事（死、殁、殇），鬼部所指非实物（魂、魅、魍），连类象都挂不上。
KEEP_REFUSE_NO = {78: "歹", 194: "鬼"}

DANG_NAME = {
    "体": "五体", "色": "五色", "方": "五方", "味": "五味", "人": "指人",
    "季": "五季", "质": "材质", "象": "物象", "脏": "五脏",
}

# 韵腹 → 五行（舌位相生映射，见 references/06）
ALT_MAP = {"i": "角", "ü": "角", "e": "徵", "a": "宫", "o": "商", "u": "羽"}
QIAN_OF = {"角": "木", "徵": "火", "宫": "土", "商": "金", "羽": "水"}
YUNFU = {
    "a": "a", "o": "o", "e": "e", "i": "i", "u": "u", "ü": "ü", "v": "ü",
    "er": "e", "ê": "e",
    "ai": "a", "ei": "e", "ao": "a", "ou": "o",
    "ia": "a", "ie": "e", "iao": "a", "iou": "o", "iu": "o",
    "ua": "a", "uo": "o", "uai": "a", "uei": "e", "ui": "e", "üe": "e",
    "an": "a", "en": "e", "ang": "a", "eng": "e", "ong": "u",
    "ian": "a", "in": "i", "iang": "a", "ing": "i",
    "uan": "a", "uen": "e", "un": "e", "uang": "a", "ueng": "e",
    "iong": "u", "ün": "ü",
    # pypinyin 把 ü 系韵母写作 v：quán→van、jūn→vn、què→ve
    "van": "a", "vn": "ü", "ve": "e", "v": "ü", "vanɡ": "a",
}


# ---------------------------------------------------------------- Unihan
def load_unihan():
    strokes, rs, mandarin = {}, {}, {}
    for fn, keys in (("Unihan_IRGSources.txt", ("kTotalStrokes", "kRSUnicode")),
                     ("Unihan_Readings.txt", ("kMandarin",))):
        with open(os.path.join(UNIHAN_DIR, fn), encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or "\t" not in line:
                    continue
                cp, field, val = line.rstrip("\n").split("\t", 2)
                if field not in keys:
                    continue
                ch = chr(int(cp[2:], 16))
                if field == "kTotalStrokes":
                    try:
                        strokes[ch] = int(val.split()[0])
                    except ValueError:
                        pass
                elif field == "kRSUnicode":
                    out = []
                    for part in val.split():
                        # 简体部首写法形如 167'.4（撇号在中间，标记「简体外旁」）。
                        # 早先只 rstrip("'") 去尾部，int("167'") 直接抛错，
                        # 导致 3878 条简体外旁归部被整条丢弃、简体字形无部首可用。
                        body = part.replace("'", "")
                        try:
                            r, e = body.split(".")
                            out.append((int(r), int(e)))
                        except ValueError:
                            continue
                    if out:
                        rs[ch] = out
                elif field == "kMandarin":
                    mandarin.setdefault(ch, val.split()[0])
    return strokes, rs, mandarin


def gb2312_level1():
    """GB2312 一级汉字 3755 字（16-55 区，按拼音序）"""
    out = []
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            try:
                ch = bytes([hi, lo]).decode("gb2312")
            except UnicodeDecodeError:
                continue
            if "\u4e00" <= ch <= "\u9fff":
                out.append(ch)
    return out


def gb2312_all():
    """GB2312 全字库 6763 字（16-87 区）：一级 3755 + 二级 3008。

    为什么收二级：起名主力字大批落在二级（楠、梓、桢、栩、樾、沐、潇、泓、灏、
    煜、曦、睿…）。只收一级时单字还能实时判，但**反查池里没有它们**——候选字
    会被悄悄漏掉，结果看着正常实则残缺。故全收，并用「级别」列区分。
    """
    out = []
    for hi in range(0xB0, 0xF8):
        for lo in range(0xA1, 0xFF):
            try:
                ch = bytes([hi, lo]).decode("gb2312")
            except UnicodeDecodeError:
                continue
            if "\u4e00" <= ch <= "\u9fff":
                out.append(ch)
    return out


def to_trad(ch, conv):
    try:
        t = conv.convert(ch)
    except Exception:
        return ch
    return t if t and t != ch else ch


# 部首的康熙笔画：Unihan kTotalStrokes 给的是现代字形笔画，个别部首古今不同。
# 康熙字典「禸」5 画，Unicode 记 4 画，差 1。只补经核对的。
RADICAL_STROKE_FIX = {114: 5}


def kangxi_strokes(ch, strokes, rs):
    """康熙笔画 = 部首康熙笔画 + 剩余笔画

    kRSUnicode 可能给多个归部（如「萬」114.8 与 140.9）。
    取「部首还原后笔画最大」的那个——康熙/姓名学口径倾向于把变形部首
    还原（艹算 6、氵算 4、阝左算 8），还原后数值必然偏大。
    """
    if ch not in rs:
        return None, None, None
    best = None
    for no, extra in rs[ch]:
        rad = RADICAL_BY_NO.get(no)
        if rad is None:
            continue
        rb = RADICAL_STROKE_FIX.get(no) or strokes.get(rad)
        if rb is None:
            continue
        tot = rb + extra
        if best is None or tot > best[0]:
            best = (tot, no, extra)
    if best is None:
        no, extra = rs[ch][0]
        return None, no, extra
    return best


def modern_radical(ch, strokes, rs):
    """简体字形自己的归部（现代/新华字典口径），返回部首号或 None。

    与 kangxi_strokes 的分工：
      · kangxi_strokes 按【繁体】取，服务康熙笔画与「康熙部首」这一事实字段
      · modern_radical 按【简体】取，服务「现代部首」这一判定字段（钦→钅=金）

    kRSUnicode 对简体字单列一条（钦 = 167'.4），这条正是现代字形上看得见的偏旁。
    多归部时先比「部首+剩余笔画」，平手时优先取有物象的部（否则落到文件行序，
    「钦」就是这样先被 76 欠部抢走、再退化到音法的）。此函数只在康熙部无物象时
    才被调用，所以不会推翻任何已有形法结论。
    """
    cand = rs.get(ch)
    if not cand:
        return None
    best = None
    for no, extra in cand:
        rad = RADICAL_BY_NO.get(no)
        if rad is None:
            continue
        rb = RADICAL_STROKE_FIX.get(no) or strokes.get(rad)
        tot = rb + extra
        has = 1 if XING_BY_NO.get(no) else 0
        key = (tot, has)
        if best is None or key > best[0]:
            best = (key, no)
    return best[1] if best else None


def yin_pai(ch):
    try:
        from pypinyin import lazy_pinyin, Style
    except ImportError:
        return None, None, "需要 pypinyin"
    try:
        fin = lazy_pinyin(ch, style=Style.FINALS, errors="ignore")
        ini = lazy_pinyin(ch, style=Style.INITIALS, errors="ignore")
        full = lazy_pinyin(ch, style=Style.TONE, errors="ignore")
    except Exception:
        return None, None, "pypinyin 取音失败"
    y = fin[0] if fin else ""
    if not y:
        return None, None, "零声母/取音失败"
    fu = YUNFU.get(y)
    if not fu:
        return y, None, f"韵腹「{y}」未定义"
    q = ALT_MAP.get(fu)
    if not q:
        return y, fu, f"韵腹 {fu} 无对应"
    return y, fu, f"{QIAN_OF[q]}"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    os.makedirs(DATA_DIR, exist_ok=True)

    strokes, rs, mandarin = load_unihan()
    print(f"Unihan 载入：笔画 {len(strokes)}，部首索引 {len(rs)}，读音 {len(mandarin)}")

    try:
        from opencc import OpenCC
        conv = OpenCC("s2t")
    except Exception as e:
        sys.exit(f"需要 opencc：{e}")

    lv1 = set(gb2312_level1())
    chars = gb2312_all()
    print(f"收录范围：GB2312 全字库 {len(chars)} 字（一级 {len(lv1)}，二级 {len(chars) - len(lv1)}）")

    rows = []
    unfound = []
    for s in chars:
        t = s if s in SELF_FORM else to_trad(s, conv)
        s_str = strokes.get(s)
        t_str = strokes.get(t, s_str)
        # 康熙笔画与康熙部首一律按繁体（正字）取：
        # 简体字 1956 年后才有，《康熙字典》里不存在；且形法看的是正字字形
        # （「东」简体看不出木，「東」是日在木中）。
        src = t if t in rs else (s if s in rs else None)
        kx = no = extra = None
        if src:
            kx, no, extra = kangxi_strokes(src, strokes, rs)
        rad_ch_src = src if src else s
        if kx is None:
            unfound.append((s, "康熙笔画缺"))

        # 拼音
        py = mandarin.get(s) or mandarin.get(t) or ""
        try:
            from pypinyin import lazy_pinyin
            py = lazy_pinyin(s, errors="ignore")[0] if py == "" else py
        except Exception:
            pass

        # ---- 规则零 干支符号（优先于形法）
        xing = None
        rule = ""
        note = ""
        rad_ch = RADICAL_BY_NO.get(no) if no else None
        why = WHY_BY_NO.get(no, "") if no else ""

        # ---- 取用部（形法用哪一个部首）
        # 康熙部首＝形符，是姓名学形法的传统依据（東→木 就是这么来的）；
        # 但它有时落在无物象的构件上（欽→欠：欠是《说文》的形符，却不是实物），
        # 此时形法必然失败、退化到音法占位。而简体字形上明明看得见偏旁（钦→钅）。
        # 规则：康熙部有物象 → 用康熙；没有 → 用现代部（有物象时），标「现代补位」。
        # 只做加法不做替换，所以不会推翻任何已有形法结论（东 仍木、腾 仍火）。
        no_kx, rad_kx = no, rad_ch
        no_use, rad_use, src_use = no_kx, rad_kx, "康熙"
        if not (no_kx and XING_BY_NO.get(no_kx)):
            mno = modern_radical(s, strokes, rs)
            if mno and XING_BY_NO.get(mno):
                no_use, rad_use, src_use = mno, RADICAL_BY_NO.get(mno), "现代补位"
        if s in HETU or s in HETU_EXTRA:
            # ---- 规则零之一 数字字（河图数）：字义即数目，无形无物，
            # 形法（四→囗部土）与义法都无从下手，唯一依据是「数」→ 河图数。
            # HETU_EXTRA 是定义域的补字（「两」＝二），判定口径与正表完全一致。
            xing, num, sd, why_ht = HETU[s] if s in HETU else HETU_EXTRA[s]
            rule = "数"
            _pre = "" if s in HETU else f"{HETU_EXTRA_WHY[s]}；"
            note = (f"{_pre}字义即数目「{num}」，无物象可指；"
                    f"《尚书大传·五行传》「{why_ht}」"
                    f"→{xing}（{sd}数之五行，非字义五行）")
            if no and XING_BY_NO.get(no) and XING_BY_NO[no] != xing:
                note += f"｜形法本为{rad_ch}部→{XING_BY_NO[no]}，此处按河图数覆盖"
            elif no and XING_BY_NO.get(no) == xing:
                note += f"｜与形法（{rad_ch}部→{xing}）恰好一致"
            elif no and not XING_BY_NO.get(no):
                note += f"｜{rad_ch}部无物象，形法本不可判"
        elif s in ZHIDI or s in TIANGAN:
            gan = s in TIANGAN
            xing = TIANGAN[s] if gan else ZHIDI[s]
            rule = "干" if gan else "支"
            label = f"十干{s}" if gan else f"十二支{s}"
            note = f"{label}→{xing}（按{'天干' if gan else '地支'}属性，优先于形法）"
            if no and XING_BY_NO.get(no) and XING_BY_NO[no] != xing:
                note += f"｜形法本为{rad_ch}部→{XING_BY_NO[no]}，此处按{'天干' if gan else '地支'}覆盖"
            elif no and XING_BY_NO.get(no) == xing:
                note += f"｜与形法（{rad_ch}部→{xing}）一致"
            elif no in FENLEIBU:
                note += f"｜{rad_ch}部为分类部（飞火·爬土·介金），无部行，不构成覆盖"
            elif no and not XING_BY_NO.get(no):
                note += f"｜{rad_ch}部无物象，形法本不可判"
        elif s in SHENGXIAO:
            # ---- 规则零之三 十二生肖（随所配地支）
            xing, zhi, is_zhi = SHENGXIAO[s]
            rule = "肖"
            if is_zhi:
                note = f"生肖{s}→{xing}（{zhi}之肖，随地支{zhi}属性，优先于形法）"
            else:
                note = (f"生肖{s}→{xing}（鸡本配酉金，但鸡为飞鸟，按使用者裁定"
                        f"从羽虫判火，不取酉金）")
            if no and XING_BY_NO.get(no) and XING_BY_NO[no] != xing:
                note += f"｜形法本为{rad_ch}部→{XING_BY_NO[no]}，此处按生肖覆盖"
            elif no and XING_BY_NO.get(no) == xing:
                note += f"｜与形法（{rad_ch}部→{xing}）一致"
            elif no in FENLEIBU:
                note += f"｜{rad_ch}部为分类部（飞火·爬土·介金），无部行，不构成覆盖"
            elif no and not XING_BY_NO.get(no):
                note += f"｜{rad_ch}部无物象，形法本不可判"
        elif s in LIQUID:
            # ---- 规则零附 酉部液体例外（字义覆盖部级金）
            xing = "水"
            rule = "液"
            note = (f"{rad_ch}部判{XING_BY_NO.get(no, '金')}，但本部指液体的字另判水："
                    f"{LIQUID[s]}")
        elif s in CHONG:
            # ---- 规则一之前：虫部分类判（全表唯一的分类部，见 bushou214.FENLEIBU）
            # 虫部把羽、介、倮混在一部，「同部同行」的前提不成立，故不给部行，
            # 按「有没有翅、有没有壳」逐字判。判据是常识，不是字形。
            xing, cls = CHONG[s]
            rule = "虫"
            note = (f"{rad_ch}部是分类部（飞火·爬土·介金，无单一部行）；"
                    f"{s}{CHONG_WHY[cls]}→{xing}")
        elif no_use and XING_BY_NO.get(no_use):
            xing = XING_BY_NO[no_use]
            rule = "形"
            if src_use == "现代补位":
                note = (f"康熙归{rad_kx}部（无物象，形法不可判）；"
                        f"按简体字形归{rad_use}部（第{no_use}部）→{xing}")
            else:
                rx = f"{rad_ch}部" if (src == s) else f"繁体{src}·{rad_ch}部"
                note = f"{rx}（第{no}部）→{xing}"
        elif s in YIFA:
            # ---- 规则二 义法
            xing, why2 = YIFA[s]
            rule = "义"
            base = ("虫部是分类部（飞火·爬土·介金），此字形旁是虫而义非虫"
                    if no in FENLEIBU else f"部首{rad_ch or '?'}无物象")
            note = f"{base}；{why2}"
        elif s in YIFA_BENBAO:
            # ---- 规则二附 义法·本包判据（无古籍明文，本包按物象/配属推出）
            xing, dang, why2 = YIFA_BENBAO[s]
            rule = "义·本包"
            base = ("虫部是分类部（飞火·爬土·介金），此字形旁是虫而义非虫"
                    if no in FENLEIBU else f"部首{rad_ch or '?'}无物象")
            note = f"{base}；{why2}（本包判据·{dang}档，非古籍明文）"
        elif s in YIFA_EXT:
            # ---- 规则二附二 拒判转判（2026-10-26 使用者裁定：除歹部、鬼部外须给出判定）
            xing, dang, why2 = YIFA_EXT[s]
            rule = "义·转判"
            base = ("虫部是分类部（飞火·爬土·介金），此字形旁是虫而义非虫"
                    if no in FENLEIBU else f"部首{rad_ch or '?'}无物象")
            note = f"{base}；{why2}（{DANG_NAME.get(dang, dang)}档）"
        elif s in YIFA_MULTI:
            xing, why2 = YIFA_MULTI[s]
            rule = "义·存疑"
            base = ("虫部是分类部（飞火·爬土·介金），此字形旁是虫而义非虫"
                    if no in FENLEIBU else f"部首{rad_ch or '?'}无物象")
            note = f"{base}；{why2}"
        else:
            # ---- 规则三 音法
            y, fu, res = yin_pai(s)
            refused = REFUSE_WHY.get(s)
            if res in WUXING:
                if refused and no in KEEP_REFUSE_NO:
                    # 歹部、鬼部按裁定保持「拒判」：判定列必须自己露出「音·拒判」，
                    # 不能只把拒判写进注栏——否则反查「属火的 10 画字」时「鬼」照样
                    # 混在候选里带一个火值，注栏没人看，等于拒判形同虚设。
                    xing, rule = res, "音·拒判"
                    note = (f"本包已复核·拒判（{refused}）；拒判档：此值仅为音法推值、"
                            f"不采用，不入候选池。韵母{y}韵腹{fu}→{ALT_MAP.get(fu)}→{res}")
                elif refused:
                    # 其余改标「音法代理」——值在表里可用，但须说清它由韵腹推出、无字义依据。
                    xing, rule = res, "音"
                    note = (f"无字义依据·音法代理（{refused}）；"
                            f"形义皆无解；韵母{y}韵腹{fu}→{ALT_MAP.get(fu)}→{res}")
                else:
                    xing, rule = res, "音"
                    note = f"形义皆无解；韵母{y}韵腹{fu}→{ALT_MAP.get(fu)}→{res}"
            else:
                rule = "拒判" if (refused and no in KEEP_REFUSE_NO) else "未定"
                note = f"形义皆无解；音法亦失败（{res}）"
                if refused:
                    note = f"本包已复核·拒判（{refused}）；{note}"

        # ---- 兼行（双属）：两条独立判据、结论不同、互不否定，三条同时满足才给
        # 主行（xing）参与统计与取用；兼行只作并列记载，不参与运算。
        jian, jian_why = "", ""
        if xing:
            # ① 主行覆盖（只「猴」一字）：原主行降为兼行
            if s in MAIN_OVERRIDE:
                w, why3, rule3 = MAIN_OVERRIDE[s]
                if w != xing:
                    jian, jian_why = xing, f"原规则给出 {xing}，改作兼行"
                    # 注整条重写，不在原注后追加——否则会出现「此处按生肖覆盖」
                    # 紧跟「主行取土」这种自相矛盾的读法
                    note = f"改判{w}：{why3}"
                    xing, rule = w, rule3
            # ② 补兼行：符号层冲突表
            if not jian:
                if s in SHUANG_FIX:
                    w, why3 = SHUANG_FIX[s]
                    if w != xing:
                        jian, jian_why = w, why3
                elif s in PEISHU and PEISHU[s][0] != xing:
                    jian = PEISHU[s][0]
                    jian_why = f"配属：{PEISHU[s][2]}"
        if jian:
            note += f"｜兼行{jian}（{jian_why}）"

        # 附加提示：与通识冲突者、纯抽象占位者
        if s in CONFLICT:
            note += f"｜⚠ {CONFLICT[s]}"
        # 音法值一律标低可靠——不是只标 PLACEHOLDER 那一批。
        # 判据本身就是「韵腹→五音」，同韵腹必同判，571 字无一例外，
        # 只标一部分会造成「没标的就是可靠值」的误读。
        if rule == "音":
            note += "｜低可靠度·仅供参考（韵腹推值，非逐字判定，同韵腹必同判）"

        if rule in ("干", "支", "肖", "液", "虫"):
            # 这四条判的是「这个字是什么」，不是「部首归哪」——一律用康熙部，
            # 不让现代归部把它们挪出虫部/酉部（萤 否则会被挪到艸部判木）。
            rad_out, no_out, src_out = rad_kx, no_kx, "康熙"
        else:
            rad_out, no_out, src_out = rad_use, no_use, src_use

        rows.append({
            "简体": s,
            "简体笔画": s_str if s_str is not None else "",
            "繁体": t,
            "繁体笔画": t_str if t_str is not None else "",
            "康熙笔画": kx if kx is not None else "",
            "部首": rad_out or "",
            "部首号": no_out or "",
            "康熙部首": rad_kx or "",
            "康熙部首号": no_kx or "",
            "归部来源": src_out,
            "读音": py,
            "五行": xing or "",
            "兼行": jian,
            "判定": rule,
            "注": note,
            "级别": "一" if s in lv1 else "二",
        })

    # ---------------- 输出 TSV
    fields = ["简体", "简体笔画", "繁体", "繁体笔画", "康熙笔画",
              "部首", "部首号", "康熙部首", "康熙部首号", "归部来源",
              "读音", "五行", "兼行", "判定", "注", "级别"]
    tsv = os.path.join(DATA_DIR, "常用汉字五行属性查询.tsv")
    with open(tsv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    js = os.path.join(DATA_DIR, "常用汉字五行属性查询.json")
    with open(js, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": {
            "范围": f"GB2312 全字库 {len(rows)} 字（一级 {len(lv1)} + 二级 {len(rows) - len(lv1)}）",
            "笔画源": "Unihan kTotalStrokes（现代规范笔画）",
            "康熙笔画": "kRSUnicode 部首号+剩余笔画，部首按康熙写法计画（氵=4、艹=6、阝左=8/右=7）",
            "判定顺序": "干支与生肖（符号层）→ 酉部液体例外 → 虫部分类判 → 形法（部首物象）→ 义法（字义物象）→ 音法（韵腹舌位）",
            "兼行": "双属：两条独立判据结论不同时并列记载，主行参与统计，兼行不参与",
            "生成": "scripts/build_dict.py",
        }, "rows": rows}, f, ensure_ascii=False, indent=1)

    # Excel 直接双击可读的版本（UTF-8 BOM，否则 Windows 下中文乱码）
    csvp = os.path.join(DATA_DIR, "常用汉字五行属性查询.csv")
    with open(csvp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    # ---------------- 统计
    cnt = Counter(r["判定"] for r in rows)
    xcnt = Counter(r["五行"] for r in rows if r["五行"])
    bucnt = Counter(r["部首"] for r in rows)
    print(f"\n写出 {tsv}\n       {js}\n       {csvp}")
    print("\n判定来源：" + "，".join(f"{k}{v}" for k, v in cnt.most_common()))
    print("五行分布：" + "，".join(f"{k}{v}" for k in WUXING for v in [xcnt.get(k, 0)]))
    print("\n字数最多的 12 个部首：" +
          "，".join(f"{k}{v}" for k, v in bucnt.most_common(12)))
    if unfound:
        print(f"\n康熙笔画缺失 {len(unfound)} 字：{''.join(s for s, _ in unfound[:40])}")

    # ---------------- 报告
    rep = os.path.join(DATA_DIR, "构建报告.md")
    with open(rep, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 常用汉字五行属性查询·构建报告\n\n")
        f.write(f"- 收录：GB2312 全字库 **{len(rows)}** 字（一级 {len(lv1)} + 二级 {len(rows) - len(lv1)}）\n")
        f.write("- 笔画源：Unihan `kTotalStrokes`（现代规范笔画）\n")
        f.write("- 康熙笔画：Unihan `kRSUnicode` 部首号+剩余笔画，部首按康熙写法计画\n")
        f.write("- 读音：Unihan `kMandarin`，缺则 pypinyin\n\n")
        f.write("## 判定来源分布\n\n| 来源 | 字数 | 占比 | 说明 |\n|---|---|---|---|\n")
        desc = {"数": "规则零之一：数字字一–十按河图数（《尚书大传》数之五行，非字义）",
                "支": "规则零：十二地支字按地支属性（优先于形法）",
                "干": "规则零：十天干字按天干属性（优先于形法）",
                "肖": "规则零：十二生肖字随所配地支（鸡例外，从飞鸟判火）",
                "液": "酉部判金，但指液体的字按字义判水（8 字）",
                "虫": "虫部分类部：飞虫火·爬虫土·介壳金（逐字判，部行已取消）",
                "形": "规则一：部首有物象，直接归行",
                "义": "规则二：部首抽象，按字义物象",
                "义·存疑": "规则二，但本表把握较低，建议复核",
                "义·本包": "规则二附：无古籍明文，本包按字义物象/配属推出（分强中弱三档）",
                "音": "规则三：形义皆无解，按韵腹舌位；另有「音法代理」附注标明可靠度",
                "音·拒判": "形义皆无解、本包复核后明确拒判（仅歹部、鬼部）；值不采用、不入候选",
                "拒判": "本包复核后明确不给结论，五行留空",
                "未定": "三级全败，空白不猜"}
        for k, v in cnt.most_common():
            f.write(f"| {k} | {v} | {v/len(rows):.1%} | {desc.get(k,'')} |\n")

        _mp = [r for r in rows if r.get("归部来源") == "现代补位"]
        f.write(f"\n## 取用部：现代补位（{len(_mp)} 字）\n\n")
        f.write("康熙部首是**形符**（《说文》的表意构件），姓名学形法沿用它——「東」日在木中故属木。"
                "但它有时落在没有物象的构件上：「欽」从欠金聲，欠是形符却不是实物，形法于是必然失败、"
                "只能退到音法占位；而简体字形上明明看得见钅旁。\n\n")
        f.write("规则：康熙部有物象 → 用康熙部；康熙部无物象 → 用简体字形自己的现代部首（若它有物象）；"
                "两者都无物象 → 落义法／音法。**只做加法不做替换**，所以「东」仍是木"
                "（康熙木部有物象，不启用现代的一部）、「腾」仍是火（不启用现代的肉部）。\n\n")
        f.write("| 字 | 康熙部（无物象） | 现代部 | 五行 | 康熙笔画 |\n|---|---|---|---|---|\n")
        for w in WUXING:
            for r in sorted(_mp, key=lambda x: x["简体"]):
                if r["五行"] == w:
                    f.write(f"| {r['简体']} | {r['康熙部首']} | {r['部首']} | {r['五行']} "
                            f"| {r['康熙笔画']} |\n")

        def ganzhi_table(title, mapping, order, scope, get=None):
            get = get or (lambda z: mapping[z])
            f.write(f"\n## {title}（规则零）\n\n{scope}\n\n")
            f.write("| 字 | 字判 | 康熙笔画·部首 | 本部归行 |\n|---|---|---|---|\n")
            for z in order:
                r = next((x for x in rows if x["简体"] == z), None)
                want = get(z)
                if not r or not r["部首号"]:
                    f.write(f"| {z} | {want} | 未收录 | — |\n")
                    continue
                bx = XING_BY_NO.get(int(r["部首号"])) or "无物象"
                if bx == "无物象":
                    tail = "无行可同"
                elif bx == want:
                    tail = "同行"
                else:
                    tail = "**部与字不同行**"
                f.write(f"| {z} | {r['五行']} | {r['康熙笔画']} 画·{r['部首']}部 "
                        f"| {bx}（{tail}） |\n")

        f.write(f"\n## 数字字（河图数，{len(HETU)} 字）\n\n")
        f.write("《尚书大传·五行传》：「天一生水，地六成之；地二生火，天七成之；"
                "天三生木，地八成之；地四生金，天九成之；天五生土，地十成之。」\n\n")
        f.write("| 字 | 数 | 生/成 | 原文 | 判 |\n|:---:|:---:|---|---|:---:|\n")
        for _z in "一二三四五六七八九十":
            _wx, _n, _sd, _why = HETU[_z]
            f.write(f"| {_z} | {_n} | {_sd} | {_why} | {_wx} |\n")
        f.write("\n**作用域只有这十个字**。百、千、万、零、两 不在河图数定义域"
                "（河图只到十），仍走原判定链。\n\n"
                "**这是「数的五行」，不是「字义五行」**。引用时必须说明是数派结论。"
                "与笔画数理（五格天干序 1-2木／3-4火／5-6土／7-8金／9-10水）"
                "**每一个数字都不同**，两套不许混称「河洛数」（辨伪台账 D-3）。\n\n"
                "与形法的关系：只有「四」原由形法判土（囗部），现按河图数覆盖为金；"
                "其余九字所在的一、二、八、乙、十 五部，本表均判「无物象」，形法本不可判。\n")

        ganzhi_table("十二地支", ZHIDI, "子丑寅卯辰巳午未申酉戌亥",
                     "地支字按地支属性判，优先于形法。子、酉、辰 三部自 2026-10-24 起"
                     "也随符号改判（子部水、酉部金、辰部土），所以这三字与本部同行。")
        ganzhi_table("十天干", TIANGAN, "甲乙丙丁戊己庚辛壬癸",
                     "天干字按天干属性判。兼作部首的只有乙（5）、己（49）、辛（160）："
                     "乙部、己部本表判「无」，无行可冲突；辛部判金，与「辛」字一致。"
                     "**天干纳入规则零，没有一部需要改归行。**")
        ganzhi_table("十二生肖", SHENGXIAO, "鼠牛虎兔龙蛇马羊猴鸡狗猪",
                     "生肖字随所配地支判，优先于五虫。全部兼作部首的生肖"
                     "（馬187、牛93、羊123、犬94、豕152、鼠208、龍212）**部也随之改判**，"
                     "所以这些字与本部同行。唯鸡从飞鸟判火，与隹部172（羽虫火）同行。\n\n"
                     "**只剩一处不同行**：兔（卯木 / 儿部10土）。蛇在虫部（分类部，无部行），"
                     "不构成不同行；猴按使用者裁定从部（主土，金为兼行）；虎木与虍部木恰好相同。",
                     get=lambda z: SHENGXIAO[z][0])
        f.write(f"\n## 酉部液体例外（{len(LIQUID)} 字）\n\n")
        f.write("酉部判金，但部中**指称液体本身**的字按字义判水。判据：所指之物为液态或\n"
                "半流质者判水；指过程、状态、动作、官名，或所指为固体/气体者随部判金。\n\n")
        f.write("| 字 | 判 | 理由 |\n|:---:|:---:|---|\n")
        for k, v in LIQUID.items():
            f.write(f"| {k} | 水 | {v} |\n")
        f.write("\n归金的一侧：酵、酿、酝、酌、配、酬、醉、醒、酗、酣、酋、酷、医、衅"
                "（动作/状态/职名）、酚、醛、酞、酶、酥（固体或气体）。\n")

        f.write("\n## 虫部分类部（46 字）\n\n")
        f.write("虫部（142）无部行——「虫」横跨羽、介、倮三类，不指向单一五行。"
                "46 字按「成虫有没有翅、有没有壳」逐字判，虫部因此退出形法。\n\n")
        f.write("| 类 | 判 | 字 | 依据 |\n|:---:|:---:|---|---|\n")
        _cref = {"飞": "羽虫属火（《大戴礼记·易本命》）",
                 "爬": "倮虫属土", "介": "介虫属金"}
        for _cls in ("飞", "爬", "介"):
            _cs = "".join(k for k, (w, c) in CHONG.items() if c == _cls)
            _w = next(w for w, c in CHONG.values() if c == _cls)
            f.write(f"| {_cls}虫 | {_w} | {_cs} | {_cref[_cls]} |\n")
        _fc = "".join(r["简体"] for r in rows
                      if str(r["部首号"]) == "142" and r["判定"].startswith("义"))
        f.write(f"| 非虫 | 按字义 | {_fc} | 形旁是虫、字义不是虫 |\n")
        f.write("| 蛇 | 火 | 蛇 | 走生肖（巳），不经分类判 |\n")

        _sj = [r for r in rows if r.get("兼行")]
        f.write(f"\n## 双属（主行 + 兼行，{len(_sj)} 字）\n\n")
        f.write("两条独立判据（形旁层 / 符号层 / 配属层）结论不同、且互不否定时并列记载。"
                "**主行参与统计与取用，兼行不参与**——两者都算会把同一个字计两次。\n\n")
        f.write("| 字 | 主行 | 兼行 | 判定来源 |\n|:---:|:---:|:---:|:---:|\n")
        for w in WUXING:
            for r in sorted(_sj, key=lambda x: x["简体"]):
                if r["五行"] == w:
                    f.write(f"| {r['简体']} | {r['五行']} | {r['兼行']} | {r['判定']} |\n")

        f.write("\n## 五行分布（只计主行）\n\n| 五行 | 字数 |\n|---|---|\n")
        for k in WUXING:
            f.write(f"| {k} | {xcnt.get(k, 0)} |\n")
        f.write("\n## 部首字数 Top20\n\n| 部首 | 字数 |\n|---|---|\n")
        for k, v in bucnt.most_common(20):
            f.write(f"| {k} | {v} |\n")

        yifa_rows = [r for r in rows if r["判定"] == "义"]
        f.write(f"\n## 义法用字清单（{len(yifa_rows)} 字，字义所指之物有古籍明文）\n\n")
        byx = defaultdict(list)
        for r in yifa_rows:
            byx[r["五行"]].append(r["简体"])
        for k in WUXING:
            if byx.get(k):
                f.write(f"- **{k}**（{len(byx[k])}）：{''.join(byx[k])}\n")

        bb_rows = [r for r in rows if r["判定"] == "义·本包"]
        f.write(f"\n## 义法·本包判据（{len(bb_rows)} 字，无古籍明文，本包推出）\n\n")
        f.write("字义指得出一个物（或属五志/五色/五方/五虫/五体等有配属的范畴），"
                "但**没有一句古籍直接说「此字属某行」**，五行由本包按物象与配属推演。"
                "分三档：强＝有形之物且归属无争议；中＝需一步推演；**弱＝只有间接关联，"
                "不用于起名补缺**。\n\n")
        f.write("| 五行 | 档 | 字 | 依据 |\n|---|---|---|---|\n")
        for z, (wx, dang, why) in sorted(YIFA_BENBAO.items(), key=lambda kv: (kv[1][1], kv[1][0])):
            f.write(f"| {wx} | {dang} | {z} | {why} |\n")

        f.write(f"\n## 义法·转判（{len(YIFA_EXT)} 字，由「拒判」解出）\n\n")
        f.write("2026-10-26 使用者裁定：除歹部、鬼部外，原拒判字仍须先给出判定再评合理性。"
                "本表只收能得到配属表或字书依据的字，**不拿音法值充数**。\n\n")
        f.write("| 五行 | 档 | 字 | 依据 |\n|---|---|---|---|\n")
        for z, (wx, dang, why) in sorted(YIFA_EXT.items(),
                                         key=lambda kv: (kv[1][1], kv[1][0])):
            f.write(f"| {wx} | {DANG_NAME.get(dang, dang)} | {z} | {why} |\n")

        rf_rows = [r for r in rows if "本包已复核·拒判" in (r.get("注") or "")]
        px_rows = [r for r in rows if "无字义依据·音法代理" in (r.get("注") or "")]
        f.write(f"\n## 复核结论：拒判 {len(rf_rows)} 字 ／ 音法代理 {len(px_rows)} 字\n\n")
        f.write("两类共同点是字义挂不上物象，区别在处置：\n\n")
        f.write("- **拒判**（歹部、鬼部）：明确不给结论。所指为事（死、殁、殇）"
                "或非实物（魂、魅、魍），连类象都挂不上。\n")
        f.write("- **音法代理**：值留在表里可用，但它是韵腹推出来的，不是字义判出来的；"
                "起名补缺时属最低一档，不能与形法、义法结论同等呈现。\n\n")
        for why, chars in REFUSE_GROUPS.items():
            f.write(f"- **{why}**（{len(chars)}）：{chars}\n")

        yin_rows = [r for r in rows if r["判定"] == "音"]
        f.write(f"\n## 音法兜底（{len(yin_rows)} 字，示例）\n\n")
        f.write("".join(r["简体"] for r in yin_rows[:120]) + "……\n")
        if unfound:
            f.write(f"\n## 康熙笔画缺失（{len(unfound)} 字）\n\n")
            f.write("".join(s for s, _ in unfound) + "\n")
    print(f"       {rep}")


if __name__ == "__main__":
    main()
