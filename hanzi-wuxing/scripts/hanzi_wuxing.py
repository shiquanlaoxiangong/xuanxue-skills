#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""汉字五行 · 五派判定器

设计原则
- 纯标准库，Windows / macOS / Linux 均可跑
- 只做「多派对照 + 裁决建议」，不生产权威答案
- 字表只收录有通行约定的常用字；查不到就明说查不到，不猜
- 数派需要的康熙笔画，**先从 6763 字字典自动取**；字典外的字才要求调用方用
  --kangxi 提供，未提供则明说跳过（不拿简体笔画冒充康熙笔画）

用法
  python hanzi_wuxing.py 梅
  python hanzi_wuxing.py 阳 明 慧
  python hanzi_wuxing.py 秋 --kangxi 9 --gb 9 --pinyin q
  python hanzi_wuxing.py 玥 --kangxi 9
  python hanzi_wuxing.py --bushou 玉
  python hanzi_wuxing.py 梅 --json

退出码
  0  正常
  1  有字查不到（仍会输出其余字）
  2  参数错误
"""

import argparse
import json
import os
import sys

# 韵母五音（新法）映射表，与 yunmu_analysis.py 共用，避免两处维护
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from yunmu_analysis import YUNFU as _YUNFU, USER_MAP as _USER_MAP, \
        ALT_MAP as _ALT_MAP, WUXING_OF as _WUXING_OF
    _HAS_YUNMU = True
except Exception:
    _HAS_YUNMU = False

# ---------------------------------------------------------------------------
# 数据
# ---------------------------------------------------------------------------

# 格式："字+拼音首字母"，用空格分隔。声母只取首字母即可（z/c/s 覆盖 zh/ch/sh）
GROUPS = {
    "木": "梅m 兰l 竹z 松s 柏b 桐t 槐h 芸y 若r 萱x 菲f 蓁z 芷z 苡y "
          "荷h 莲l 花h 英y 荣r 柯k 栋d 梁l 榆y 柳l 梓z 枫f 桦h 樱y 杉s "
          "禾h 稼j 穗s 苗m 茗m 苍c 蓉r 芷z 莆p 蓁z 蕊r 蘅h 竹z 林l 森s",
    "火": "日r 明m 晖h 晴q 昀y 昊h 昕x 煜y 烨y 焕h 熙x 灿c 光g 辉h 耀y "
          "曦x 晗h 旻m 暖n 旭x 昭z 晨c 景j 晞x 晟s 炅j 焱y 炳b 燊s 炀y "
          "亮l 星x 曜y 晗h",
    "土": "坤k 培p 城c 基j 坦t 均j 墨m 圣s 峰f 岳y 岩y 宇y 宏h 宜y 宥y "
          "磊l 砚y 垣y 垚y 圭g 堃k 均j 塔t 壤r 埕c 境j 增z 塘t 坚j 堂t 山s 国g",
    "金": "铭m 锋f 钧j 锐r 锦j 锡x 铎d 鑫x 瑾j 瑜y 琳l 玥y 珊s 琦q 瑞r "
          "剑j 刚g 利l 白b 银y 铮z 钰y 铄s 铮z 铁t 锐r 铛d 镜j 钟z 钺y "
          "孰s 韶s 韵y 铃l",
    "水": "水s 江j 河h 清q 涵h 润r 洁j 沐m 沛p 泓h 洪h 渊y 洋y 泽z 霖l "
          "雪x 雯w 霏f 冰b 淼m 慧h 智z 玄x 黑h 雨y 溪x 涛t 波b 潮c "
          "湘x 洛l 淮h 浦p 淇q 潇x 澜l 淳c 泊b 沉c 海h 湖h 洋y",
}

# 义派无定论（独体或抽象），形派也多半失效
UNDETERMINED = "王 文 大 小 天 一 之 乃 凡 中 和 元 亨 永 二 三 又 己 力"

# 例外：义派 ≠ 形派。只收有明确理由的，格式 (义, 形, 拼音首字母, 理由)
OVERRIDES = {
    "秋": ("金", "木", "q", "暑退收敛，秋属西；禾旁只是作物本体，不表节令"),
    "阳": ("火", "土", "y", "日光、阳气升腾；阝为阜，只是地形"),
    "慧": ("水", "火", "h", "智属水；从心，心属火"),
    "智": ("水", "火", "z", "智属水；从日，日属火"),
    "稳": ("土", "木", "w", "安稳承载；禾旁仅为声符来源"),
    "稼": ("土", "木", "j", "稼穑为土事；禾旁为作物本体"),
    "春": ("木", "火", "c", "春属东、主生发；从日，日属火"),
}

# 一字多解：不裁决，只报各说。这是本工具最重要的功能之一
MULTI = {
    "龙": ("水／土／火", "无解", "l",
           "掌云雨属水；辰为土属土；阳气升腾属火。三说并存，各有所据，须按用途取"),
}

# 声母 → 发音部位（依张炎《词源》五音分类）
PART = {
    "b": "唇", "p": "唇", "m": "唇", "f": "唇",
    "d": "舌", "t": "舌", "n": "舌", "l": "舌",
    "j": "牙", "q": "牙", "x": "牙",
    "z": "齿", "c": "齿", "s": "齿", "r": "齿",
    "g": "喉", "k": "喉", "h": "喉",
}

# 部位 → 五音 → 五行（《五方元音》）
PART_WX = {"喉": ("宫", "土"), "齿": ("商", "金"), "牙": ("角", "木"),
           "舌": ("徵", "火"), "唇": ("羽", "水")}

# 五格天干序（熊崎健翁 1918）
WUGE = {1: "木", 2: "木", 3: "火", 4: "火", 5: "土",
        6: "土", 7: "金", 8: "金", 9: "水", 0: "水"}

# 河图数（《尚书大传·五行传》）——按笔画数取位用
HETU = {1: "水", 6: "水", 2: "火", 7: "火", 3: "木",
        8: "木", 4: "金", 9: "金", 5: "土", 0: "土"}

# 数字字（一–十）的河图数：按**字义所指的数目**取位，不是按笔画取位。
# 二者会冲突：「四」字义 4→金，但康熙 5 画→土。数字字以字义数为准。
try:
    from bushou214 import HETU as HETU_CHAR
except ImportError:  # 允许脱离包内目录单独运行
    HETU_CHAR = {}

# 部首归行不再内建：统一取 bushou214.py（214 部唯一口径，与字典同源）。
# 详见 references/05-部首归行表.md（由 gen_bushou_md.py 生成）。


def _parse(s):
    """'梅m 兰l' -> {'梅': 'm', '兰': 'l'}"""
    out = {}
    for item in s.split():
        if len(item) >= 2:
            out[item[:-1]] = item[-1].lower()
    return out


CHAR_TABLE = {}
for _wx, _s in GROUPS.items():
    for _ch, _ini in _parse(_s).items():
        CHAR_TABLE.setdefault(_ch, (_wx, _wx, _ini))

for _ch in UNDETERMINED.split():
    CHAR_TABLE.setdefault(_ch, ("无", "无", ""))

for _ch, (_yi, _xing, _ini, _why) in OVERRIDES.items():
    CHAR_TABLE[_ch] = (_yi, _xing, _ini)

for _ch, (_yi, _xing, _ini, _why) in MULTI.items():
    CHAR_TABLE[_ch] = (_yi, _xing, _ini)


def bushou_info(b):
    """查一个部首/偏旁的归行。返回 dict；查不到返回 None。
    数据源是 bushou214.py，与字典的形法判定同一份，不另存一套。"""
    try:
        from bushou214 import (COMPAT, EXCEPTION, JIANTI_ALIAS, NO_BY_RADICAL,
                               RADICAL_BY_NO, WHY_BY_NO, XING_BY_NO)
    except ImportError:
        return None
    no = NO_BY_RADICAL.get(b)
    alias_of = None
    if no is None and b in JIANTI_ALIAS:
        no = JIANTI_ALIAS[b]
        alias_of = RADICAL_BY_NO.get(no)
    if no is None:
        return None
    rad = RADICAL_BY_NO.get(no)
    return {
        "部首": rad, "号": no, "五行": XING_BY_NO.get(no) or "无",
        "依据": WHY_BY_NO.get(no, ""),
        "别名": f"{b} 是 {alias_of}（第{no}部）的变形" if alias_of and alias_of != b else None,
        "例外": EXCEPTION.get(rad),
        "通行异说": COMPAT.get(rad),
    }


# ---------------------------------------------------------------------------
# 6763 字字典（形态：assets/data/常用汉字五行属性查询.tsv）
# 用途只有两个：①补康熙笔画，让数派不再是空档；②给出字典口径作对照
# 注意：字典口径是「形旁类属」，与上方精判（义主形辅）不是同一套规矩，只并列不混用
# ---------------------------------------------------------------------------
DICT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets", "data", "常用汉字五行属性查询.tsv")
_DICT_INDEX = None


def dict_index():
    global _DICT_INDEX
    if _DICT_INDEX is not None:
        return _DICT_INDEX
    _DICT_INDEX = {}
    try:
        import csv
        if os.path.exists(DICT_PATH):
            with open(DICT_PATH, encoding="utf-8") as f:
                for row in csv.DictReader(f, delimiter="\t"):
                    _DICT_INDEX[row["简体"]] = row
    except Exception:
        _DICT_INDEX = {}
    return _DICT_INDEX


def dict_lookup(ch):
    return dict_index().get(ch)


# 字典外的字：从 Unihan 取康熙笔画与部首（需要 opencc；取不到就返回 None，不猜）
_UNIHAN = None


def unihan_info(ch):
    global _UNIHAN
    try:
        if _UNIHAN is None:
            from build_dict import load_unihan
            from opencc import OpenCC
            strokes, rs, mandarin = load_unihan()
            _UNIHAN = (strokes, rs, mandarin, OpenCC("s2t"))
        strokes, rs, mandarin, conv = _UNIHAN
        from build_dict import kangxi_strokes, modern_radical, to_trad
        from bushou214 import RADICAL_BY_NO, XING_BY_NO
        t = to_trad(ch, conv)
        src = t if t in rs else (ch if ch in rs else None)
        if not src:
            return None
        kx, no, _ = kangxi_strokes(src, strokes, rs)
        # 取用部双轨：康熙部无物象时按简体字形（现代部首）补位，与字典构建同一规则。
        # 否则「钦」这类字在实时判定里仍会落空。
        no_use, src_tag = no, "康熙"
        if not (no and XING_BY_NO.get(no)):
            mno = modern_radical(ch, strokes, rs)
            if mno and XING_BY_NO.get(mno):
                no_use, src_tag = mno, "现代补位"
        return {"康熙笔画": kx, "部首号": no_use, "部首": RADICAL_BY_NO.get(no_use),
                "康熙部首号": no, "康熙部首": RADICAL_BY_NO.get(no), "归部来源": src_tag}
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 判定
# ---------------------------------------------------------------------------

def shu_pai(n):
    if n is None:
        return None, None
    return WUGE[n % 10], HETU[n % 10]


def yin_pai(ini):
    if not ini:
        return None, None, "未提供读音"
    ini = ini.lower()
    if ini in ("y", "w", "a", "e", "o"):
        return None, None, "零声母，中古属影/喻母归喉，今音近牙或近唇——歧，不采"
    part = PART.get(ini[0])
    if not part:
        return None, None, "声母不在五音分类内"
    yin, wx = PART_WX[part]
    return wx, f"{part}音（{yin}）", ""


def auto_initial(ch):
    """用 pypinyin 取声母，字表外也能算音派"""
    try:
        from pypinyin import lazy_pinyin, Style
    except ImportError:
        return ""
    r = lazy_pinyin(ch, style=Style.INITIALS, errors="ignore")
    return r[0] if r else ""


def decide(ch, yi, xing):
    if yi == "未收录":
        return "义形待判", "本字不在内置字表内。音/数/韵三派已给出；义派与形派须按 references/01、05 人工判，工具不替你猜。"
    if ch in MULTI:
        return "不给单解", MULTI[ch][3]
    if yi == "无" and xing == "无":
        return "无定论", "义形两派皆无解。不判，比硬套一个数理结论诚实。"
    if yi == "无":
        return xing, "义派无解，退形派。"
    if xing == "无":
        return yi, "形派无解（独体或抽象），取义派。"
    if yi == xing:
        return yi, "义形同向，最稳。"
    why = OVERRIDES.get(ch, ("", "", "", ""))[3]
    tail = f"（{why}）" if why else ""
    return yi, f"义形相违 → 义主形辅，取{yi}（{xing}为辅）{tail}。理由：五行类象根于物象，部首只是物象的化石记录。"


def yunmu_pai(ch, kind="alt"):
    """韵母五音（新法，非古法）。返回 (韵母, 韵腹, 结论, 备注)"""
    if not _HAS_YUNMU:
        return None, None, None, "映射表未加载"
    try:
        from pypinyin import lazy_pinyin, Style
    except ImportError:
        return None, None, None, "需要 pypinyin：pip install pypinyin"
    r = lazy_pinyin(ch, style=Style.FINALS, errors="ignore")
    y = r[0] if r else ""
    if not y:
        return y, None, None, "取不到韵母"
    fu = _YUNFU.get(y)
    if fu is None:
        return y, None, None, f"韵腹「{y}」未定义"
    mp = _ALT_MAP if kind == "alt" else _USER_MAP
    q = mp.get(fu)
    if not q:
        return y, fu, None, f"韵腹 {fu} 在本映射中无位"
    return y, fu, f"{q}（{_WUXING_OF[q]}）", ""


def judge(ch, kangxi=None, gb=None, pinyin=None, yunmu=False, yunmu_map="alt"):
    rec = CHAR_TABLE.get(ch)
    if rec is None:
        yi, xing, ini = "未收录", "未收录", ""
        outside = True
    else:
        yi, xing, ini = rec
        outside = False
    if pinyin:
        ini = pinyin
    elif not ini:
        ini = auto_initial(ch)

    d = dict_lookup(ch)
    u = None if d else unihan_info(ch)
    kx_src = "参数" if kangxi is not None else ("简体" if gb is not None else "无")
    if kangxi is None and gb is None:
        v = (d.get("康熙笔画") or "").strip() if d else ""
        if v.isdigit():
            kangxi, kx_src = int(v), "字典"
        elif u and u.get("康熙笔画"):
            kangxi, kx_src = int(u["康熙笔画"]), "Unihan"

    # 字表外的字：形派可从部首归行补出（形法本来就是按部首判）
    xing_show = "未收录" if outside else (xing if xing != "无" else "无解")
    xing_note = ""
    xing_src = ""
    if outside:
        wuxing_d = (d.get("五行") or "").strip() if d else ""
        rule_d = (d.get("判定") or "").strip() if d else ""
        if wuxing_d in ("木", "火", "土", "金", "水") and rule_d == "形":
            # 字典里有、且是形旁判的：这就是本字的形派结论，不是「未收录」
            xing_show = wuxing_d
            xing_src = "字典"
            tag = "，现代补位" if d.get("归部来源") == "现代补位" else ""
            xing_note = f"{d['部首']}部→{wuxing_d}，字典口径{tag}"
        elif u and u.get("部首号"):
            from bushou214 import XING_BY_NO, FENLEIBU
            no = u["部首号"]
            if no in FENLEIBU:
                xing_show, xing_note = "未定", "分类部（飞火·爬土·介金），字典外须按有无翅壳人工判"
            elif XING_BY_NO.get(no):
                xing_show = XING_BY_NO[no]
                xing_src = "实时"
                tag = "，现代补位" if u.get("归部来源") == "现代补位" else ""
                if tag:
                    xing_note = (f"康熙归{u['康熙部首']}部（无物象）；按简体字形归"
                                 f"{u['部首']}部（第{no}部）→{xing_show}，现代补位")
                else:
                    xing_note = f"{u['部首']}部（第{no}部）→{xing_show}，单边依据"

    wuge, hetu = shu_pai(kangxi if kangxi is not None else gb)
    yin, yin_part, yin_note = yin_pai(ini)
    verdict, reason = decide(ch, yi, xing)
    _drule = (d or {}).get("判定", "")
    _refused = "已复核·拒判" in ((d or {}).get("注") or "")
    _num = HETU_CHAR.get(ch)
    if _num:
        # 数字字：字义就是数目，没有物象可指，义派/形派本不适用；
        # 唯一依据是「数 → 五行」，而数只有河图数是典籍明文。
        _nwx, _num_n, _sd, _why = _num
        verdict = f"{_nwx}（河图数·{_sd}数）"
        reason = (f"字义即数目「{_num_n}」，无物象可指，义派与形派本不适用"
                  f"（形法本是{d['部首'] if d else '?'}部）。按《尚书大传·五行传》"
                  f"「{_why}」取{_nwx}。**这是「数的五行」，不是「字义五行」**；"
                  + ("本字笔画数恰好同宫，按笔画取位结论一致。"
                     if hetu == _nwx else
                     f"若按笔画（{kangxi if kangxi is not None else gb} 画）取位会得 {hetu}，"
                     f"是另一套算法，不可混用。"))
    elif outside and _refused:
        # 字典已逐字复核、明确拒判 → 裁决直接说「无依据」，不许再让用户去人工判
        verdict = "无五行依据（已复核·拒判）"
        _g = d.get("注", "").split("；")[0].removeprefix("本包已复核·拒判（")
        _g = _g[:-1] if _g.endswith("）") else _g   # 去掉 build_dict 加的外层括号
        reason = (f"本字部首（{d.get('部首','')}部）无可取物象，本包已逐字复核，"
                  f"确认字义指不出一个物，拒绝硬判。字典里的音法值只是韵母占位，不可用。"
                  f"原因：{_g}")
    elif outside and _drule.startswith("义") and xing_show not in ("木", "火", "土", "金", "水"):
        # 形派无解（部首确实无物象），而字典已按字义判过 → 用字典义判做裁决，
        # 不能再报「义形待判」自相矛盾。
        verdict = f"{d['五行']}（字典义判·{_drule}）"
        reason = (f"形派无解（{d.get('部首','')}部无可取物象），本字不在精判字表；"
                  f"字典按字义判定为{d['五行']}（{_drule}）：{d.get('注','')}。"
                  f"依据强度见字典口径行的档位说明。")
    elif outside and xing_show in ("木", "火", "土", "金", "水"):
        if xing_src == "字典" and _drule.startswith("义"):
            # 字典已按字义判过（义/义·本包/义·存疑），就别再说「义派待人工判」
            verdict = f"{xing_show}（字典义判·{_drule}）"
            reason = (f"不在精判字表，但字典已按字义判定（{_drule}）：{d.get('注','')}。"
                      f"依据强度见字典口径行的档位说明。")
        elif xing_src == "字典":
            verdict = f"{xing_show}（字典口径）"
            reason = (f"不在精判字表，义派待人工判；形派按{d['部首']}部归行给出"
                      f"（字典口径，形旁类属非字义）。可复现，但没做过字义复核。")
        elif xing_src == "实时":
            verdict = f"{xing_show}（形派单边）"
            reason = (f"字典外字，义派待人工判；形派按{u['部首']}部归行给出。"
                      f"起名可用，但须知道这是单边依据。")
        else:
            verdict = f"{xing_show}（形派单边）"
            reason = "形派单边依据，义派待人工判。"
    out = {
        "字": ch,
        "字表外": outside,
        "义派": ("不适用（字义即数目，无物象可指）" if _num else
                 (("未收录" if not _drule.startswith("义")
                   else f"{d['五行']}（字典义判·{_drule}）") if outside
                  else (yi if yi != "无" else "无定论"))),
        "形派": ("不适用（数字字取河图数，不取形法）" if _num else xing_show),
        "形派源": xing_src,
        "形派注": xing_note,
        "数派": {"五格": wuge, "河图": hetu,
                 "笔画": kangxi if kangxi is not None else gb,
                 "口径": "康熙" if kangxi is not None else ("简体" if gb is not None else "未提供"),
                 "来源": kx_src}
                if wuge else None,
        "音派": {"行": yin, "部位": yin_part, "备注": yin_note} if yin else {"行": None, "备注": yin_note},
        "裁决": verdict,
        "理由": reason,
    }
    if d:
        out["字典口径"] = {
            "五行": d.get("五行", ""), "兼行": d.get("兼行", ""),
            "判定": d.get("判定", ""), "康熙笔画": d.get("康熙笔画", ""),
            "部首": d.get("部首", ""), "注": d.get("注", ""),
        }
    if yunmu:
        y, fu, res, note = yunmu_pai(ch, yunmu_map)
        out["韵母派"] = {"韵母": y, "韵腹": fu, "结论": res,
                        "备注": note, "映射": "舌位相生" if yunmu_map == "alt" else "原方案"}
    return out


def fmt(r):
    L = [f"字：{r['字']}"]
    if HETU_CHAR.get(r["字"]):
        L.append("  ※ 数字字（一–十）：字义就是数目，没有物象，义派与形派本不适用；"
                 "按河图数判，不是按字义判")
    elif r.get("字表外"):
        src = r.get("形派源") or ""
        if src == "字典":
            L.append("  ※ 不在精判字表（202 字），义派待人工判；"
                     "形派取自 6763 字字典的形旁类属，可复现但不等于字义")
        elif src == "实时":
            L.append("  ※ 字典外字：义派未收录，须按 references/01、05 人工判；"
                     "形派按部首实时给出，为单边依据")
        else:
            L.append("  ※ 字表外：义派、形派均未收录，须按 references/01、05 人工判")
    L.append(f"  义派：{r['义派']}")
    L.append(f"  形派：{r['形派']}" + (f"（{r['形派注']}）" if r.get("形派注") else ""))
    s = r["数派"]
    _h = HETU_CHAR.get(r["字"])
    if _h:
        _nwx, _n, _sd, _why = _h
        _by_stroke = f"{s['河图']}" if s else "—"
        if s and _by_stroke == _nwx:
            L.append(f"  数派：河图（按字义数目）{_n}→{_nwx}　"
                     f"※ 数字字取字义数；本字笔画数 {s['笔画']} 恰好同宫，两者一致")
        else:
            L.append(f"  数派：河图（按字义数目）{_n}→{_nwx}　※ 数字字取字义数，不取笔画；"
                     f"若按 {s['笔画'] if s else '?'} 画取位会得 {_by_stroke}，不当用")
    elif s:
        srcmap = {"字典": "，康熙笔画取自 6763 字字典", "Unihan": "，康熙笔画由 Unihan 实时算", "简体": "，无康熙笔画，按简体折算"}
        L.append(f"  数派：五格 {s['笔画']}画→{s['五格']} ／ 河图 {s['笔画']}→{s['河图']}"
                 f"（{s['口径']}制{srcmap.get(s['来源'], '')}）")
    else:
        L.append("  数派：未提供笔画，跳过"
                 "（本字不在 6763 字典内；先用 chaxun.py 查康熙笔画，再用 --kangxi 传入）")
    y = r["音派"]
    if y.get("行"):
        L.append(f"  音派：{y['部位']}→{y['行']}")
    else:
        L.append(f"  音派：{y['备注']}")
    y2 = r.get("韵母派")
    if y2:
        if y2.get("结论"):
            L.append(f"  韵母派：{y2['韵母']}（韵腹 {y2['韵腹']}）→ {y2['结论']}"
                     f"　【新法·{y2['映射']}，非古法】")
        else:
            L.append(f"  韵母派：{y2['韵母']}（韵腹 {y2['韵腹']}）—— {y2['备注']}")
    L.append(f"  裁决：{r['裁决']}　{r['理由']}")
    d = r.get("字典口径")
    if d:
        jian = f"兼{d['兼行']}" if d.get("兼行") else ""
        lab = "音·韵母占位" if d["判定"] == "音" else d["判定"]
        line = (f"  字典口径：{d['五行']}{('（' + jian + '）') if jian else ''}"
                f"（判定来源 {lab}；康熙 {d['康熙笔画']} 画，{d['部首']}部）")
        if d["判定"] == "音":
            refuse = "本包已复核、确认无可指物象，拒绝硬判；" if "已复核·拒判" in (d.get("注") or "") else ""
            L.append(line + f"　⚠ {refuse}此五行按韵母韵腹映射得出，"
                            "等同占位值，不与形法结论同等采信")
        elif d["判定"] == "义·本包":
            note = d.get("注") or ""
            if "强档" in note:
                L.append(line + "　※ 本包判据·强档：字义即有形之物，物之归属无争议（非古籍明文）")
            elif "中档" in note:
                L.append(line + "　※ 本包判据·中档：需一步配属推演，非古籍明文，可复核")
            else:
                L.append(line + "　※ 本包判据·弱档：仅有间接关联（方位／器物材质／通假），"
                                "只作参照，不当判定用，不进起名补缺")
        elif d["五行"] and d["五行"] != r["裁决"]:
            basis = ("形旁类属" if d["判定"] == "形"
                     else f"字典规则链（判定来源 {d['判定']}）")
            L.append(line + f"　※ {basis}，与上方精判不是同一套规矩，只并列不混用")
        else:
            L.append(line)
    return "\n".join(L)


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(
        description="汉字五行五派判定器（义/形/数/音 + 裁决建议）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="例：python hanzi_wuxing.py 阳 --kangxi 17 --pinyin y")
    ap.add_argument("chars", nargs="*", help="要判定的汉字，可多个")
    ap.add_argument("--kangxi", type=int, help="该字的康熙字典笔画数")
    ap.add_argument("--gb", type=int, help="该字的简体笔画数（无康熙笔画时用）")
    ap.add_argument("--pinyin", help="该字的拼音首字母，如 y / zh 取 z")
    ap.add_argument("--bushou", help="只查某个部首的归行")
    ap.add_argument("--yunmu", action="store_true",
                    help="附出韵母五音（新法，需 pypinyin；与古法五音不是一回事）")
    ap.add_argument("--yunmu-map", choices=["alt", "user"], default="alt",
                    help="韵母映射：alt=舌位相生（默认）／user=原方案 o宫 a商 e角 i徵 u羽")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    a = ap.parse_args(argv)

    if a.bushou:
        info = bushou_info(a.bushou)
        if info is None:
            print(f"部首「{a.bushou}」：不在康熙 214 部内，也不是已知的简化变形。")
            print("可能是构件而非部首，或输入有误。完整表见 references/05-部首归行表.md")
            return 1
        if a.json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return 0
        L = [f"部首「{info['部首']}」（第{info['号']}部）→ {info['五行']}"]
        if info["别名"]:
            L.append(f"  {info['别名']}")
        L.append(f"  依据：{info['依据']}")
        if info["五行"] == "无":
            L.append("  → 形法在此失效：本部下各字走义法，义法无解再走音法（字典里标「音」的即占位值）")
        if info["例外"]:
            L.append(f"  ⚠ 例外（未走物象依据）：{info['例外']}")
        if info["通行异说"]:
            w, why = info["通行异说"]
            if w == info["五行"]:
                L.append(f"  另有异说：{why}")
            else:
                L.append(f"  通行异说：{w} —— {why}")
                L.append(f"  ↑ 与本表不同，本表取{info['五行']}")
        L.append("  注：这是形法口径（与字典同源）。单字精判仍以义为主。")
        print("\n".join(L))
        return 0

    if not a.chars:
        ap.print_help()
        return 2

    if len(a.chars) > 1 and (a.kangxi is not None or a.gb is not None or a.pinyin):
        print("提示：--kangxi / --gb / --pinyin 只对单字生效；多字输入已忽略这些参数。",
              file=sys.stderr)
        a.kangxi = a.gb = a.pinyin = None

    results = [judge(c, a.kangxi, a.gb, a.pinyin,
                     yunmu=a.yunmu, yunmu_map=a.yunmu_map) for c in a.chars]

    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(fmt(r))
            print()
        if len(results) > 1:
            cnt = {}
            for r in results:
                cnt[r["裁决"]] = cnt.get(r["裁决"], 0) + 1
            print("汇总：" + "，".join(f"{k}×{v}" for k, v in cnt.items()))
            print("提示：多字组合的五行不是简单相加，还须看字义搭配、音律、以及与八字的接口。")

    return 1 if any(r.get("字表外") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
