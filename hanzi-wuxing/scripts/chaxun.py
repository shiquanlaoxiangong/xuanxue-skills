# -*- coding: utf-8 -*-
"""
常用汉字五行属性查询 —— 查询工具
==========================

按字查：   python chaxun.py 清 龙 梅
按笔画查： python chaxun.py --bi 8            （简体笔画）
           python chaxun.py --kx 12           （康熙笔画）
按五行查： python chaxun.py --wx 木
组合反查： python chaxun.py --bi 8 --wx 木
           python chaxun.py --kx 12 --wx 水 --limit 50
           python chaxun.py --wx 木 --rule 形   （只看形法判定的）
           python chaxun.py --kx 13 --wx 木 --lv 1（只出一级常用字）

供其他技能／程序调用：
           python chaxun.py 清 --json            stdout 只有 JSON，不含提示行
           python chaxun.py --kx 8 --wx 木 --json --min-reliability high
           —— --json 输出全量，不受 --limit 限制；提示信息走 stderr
           —— 每条带「可靠度」(high/mid/low/none) 与「可用于起名」(bool)

收录 GB2312 全字库 6763 字（一级 3755 + 二级 3008）。二级里有大量起名主力字
（楠、梓、桢、栩、樾、沐、潇、泓、灏、煜、曦、睿），反查时必须能看到。

字典外（生僻字）的字会自动回退到实时判定，不会查不到。
"""
import argparse
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "assets", "data", "常用汉字五行属性查询.tsv")
UNIHAN_DIR = os.path.join(ROOT, "assets", "unihan")

sys.path.insert(0, HERE)
from bushou214 import (RADICAL_BY_NO, XING_BY_NO, WHY_BY_NO,  # noqa: E402
                       FENLEIBU, CHONG_WHY, HETU)
from yifa import YIFA, YIFA_MULTI, CONFLICT, PLACEHOLDER, PEISHU  # noqa: E402
from yifa_benbao import YIFA_BENBAO, REFUSE_WHY  # noqa: E402
from build_dict import ALT_MAP, QIAN_OF, YUNFU  # noqa: E402

WUXING = ["木", "火", "土", "金", "水"]
_CACHE = None
_CTX = None

# 可靠度档位：给调用方一个能直接判断的字段，不必先读懂「判定」列的行话。
#   high  部首物象、字书明文、符号属性 —— 可直接用
#   mid   本包立判但非古籍明文 —— 可用，引用时应说明
#   low   音法韵腹推导 / 义法存疑 —— 仅供参考，同韵腹必同判
#   none  明确不给结论（拒判、未定、未收录）—— 不得用于起名
RELIABILITY = {
    "形": "high", "虫": "high", "支": "high", "干": "high",
    "肖": "high", "数": "high", "液": "high",
    "义": "high", "义·转判": "high",
    "义·本包": "mid",
    "义·存疑": "low", "音": "low",
    "音·拒判": "none", "未定": "none", "未收录": "none",
}
_REL_ORDER = {"high": 3, "mid": 2, "low": 1, "none": 0}


def enrich(r):
    """补两个派生字段，不动原有的十六列。

    「判定」列写的是判据来源（形／音／义…），别的技能调用时得先懂这套行话才知道
    这个值能不能用。这里直接给档位与可用性，省掉那层解析。
    """
    rel = RELIABILITY.get((r.get("判定") or "").strip(), "none")
    out = dict(r)
    out["可靠度"] = rel
    out["可用于起名"] = rel in ("high", "mid")
    return out


def rel_ok(rule, floor):
    """floor 为 None 时不过滤，保留既有行为。"""
    if not floor or floor == "any":
        return True
    return _REL_ORDER.get(RELIABILITY.get(rule, "none"), 0) >= _REL_ORDER[floor]


def load():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    if not os.path.exists(DATA):
        sys.exit(f"字典不存在：{DATA}\n请先运行  python build_dict.py")
    with open(DATA, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    _CACHE = rows
    return rows


def ctx():
    """Unihan 索引（仅查字典外的字时才载入）"""
    global _CTX
    if _CTX is None:
        from build_dict import load_unihan
        from opencc import OpenCC
        strokes, rs, mandarin = load_unihan()
        _CTX = (strokes, rs, mandarin, OpenCC("s2t"))
    return _CTX


def _fallback_blank(ch, why):
    """字典外且本环境无 Unihan／opencc 时的占位记录：把崩溃换成一句人话。

    公开分发版（不带 34MB Unihan）里，繁体、GBK 扩展字（玥、頡、龍…）都会走到这里。
    给 traceback 是最差的结果——用户以为技能坏了，其实只是这一档数据没随包。
    """
    return {"简体": ch, "简体笔画": "", "繁体": "", "繁体笔画": "",
            "康熙笔画": "", "部首": "", "部首号": "", "康熙部首": "",
            "康熙部首号": "", "归部来源": "", "读音": "",
            "五行": "", "兼行": "", "判定": "未收录",
            "注": why, "级别": ""}


def fallback(ch):
    """字典外的字：用同一条规则链实时判定。

    本函数依赖 Unihan 索引（assets/unihan，约 34MB）与 opencc。精简发行版不带这两样，
    此时不抛异常，退化为「未收录」并说明原因。
    """
    try:
        return _fallback_full(ch)
    except ImportError as e:
        miss = getattr(e, "name", "") or "依赖"
        return _fallback_blank(
            ch,
            f"「{ch}」不在 GB2312 6763 字库内，且本机缺少实时判定所需的数据/依赖"
            f"（{miss}）。精简发行版只覆盖 6763 个常用字；要判字典外的字，"
            f"需补回 assets/unihan/ 并安装 opencc。**不是这个字没有五行，是这一档没随包**。")
    except Exception as e:
        return _fallback_blank(ch, f"「{ch}」不在 6763 字库内，实时判定失败（{type(e).__name__}）。")


def _fallback_full(ch):
    from build_dict import kangxi_strokes, to_trad, yin_pai
    strokes, rs, mandarin, conv = ctx()
    t = to_trad(ch, conv)
    src = t if t in rs else (ch if ch in rs else None)
    kx = no = None
    if src:
        kx, no, _ = kangxi_strokes(src, strokes, rs)
    py = mandarin.get(ch) or mandarin.get(t) or ""
    rad = RADICAL_BY_NO.get(no) if no else None
    xing = rule = ""
    note = ""
    if ch in HETU:
        xing, _n, _sd, _why = HETU[ch]
        rule, note = "数", f"字义即数目「{_n}」；《尚书大传》「{_why}」→{xing}（{_sd}数）"
    elif no in FENLEIBU:
        # 分类部不能靠字形判——字典外的虫部字（蚯、蚓、蟑、螂）没有收录，
        # 强行给值就是编。宁可说「判不了」。
        rule = "未定"
        note = (f"{rad}部是分类部（飞火·爬土·介金），部行已取消；"
                f"字典外的字需按「有没有翅、有没有壳」人工判，本工具不猜")
    elif no and XING_BY_NO.get(no):
        xing, rule = XING_BY_NO[no], "形"
        note = f"{rad}部（第{no}部）→{xing}"
    elif ch in YIFA:
        xing, why = YIFA[ch]
        rule, note = "义", f"部首{rad or '?'}无物象；{why}"
    elif ch in YIFA_MULTI:
        xing, why = YIFA_MULTI[ch]
        rule, note = "义·存疑", f"部首{rad or '?'}无物象；{why}"
    elif ch in YIFA_BENBAO:
        xing, dang, why = YIFA_BENBAO[ch]
        rule = "义·本包"
        note = f"部首{rad or '?'}无物象；{why}（本包判据·{dang}档，非古籍明文）"
    else:
        y, fu, res = yin_pai(ch)
        if res in WUXING:
            xing, rule = res, "音"
            note = f"形义皆无解；韵母{y}韵腹{fu}→{ALT_MAP.get(fu)}→{res}"
            if ch in REFUSE_WHY:
                note = f"本包已复核·拒判（{REFUSE_WHY[ch]}）；{note}"
        else:
            rule = "未定"
            note = f"形义皆无解；音法失败（{res}）"
    if ch in CONFLICT:
        note += f"｜⚠ {CONFLICT[ch]}"
    jian = ""
    if xing and ch in PEISHU and PEISHU[ch][0] != xing:
        jian = PEISHU[ch][0]
        note += f"｜兼行{jian}（配属：{PEISHU[ch][2]}）"
    return {
        "简体": ch,
        "简体笔画": strokes.get(ch, ""),
        "繁体": t,
        "繁体笔画": strokes.get(t, ""),
        "康熙笔画": kx if kx is not None else "",
        "部首": rad or "",
        "部首号": no or "",
        "读音": py,
        "五行": xing,
        "兼行": jian,
        "判定": rule,
        "注": note,
        "级别": "",
        "_字典外": True,
    }


# ---------------------------------------------------------------- 显示
def bar(text, n=78):
    """中文按 2 列宽对齐"""
    w = sum(2 if ord(c) > 127 else 1 for c in text)
    return text + " " * max(0, n - w)


def show_detail(r):
    print("─" * 78)
    if r.get("判定") == "未收录":
        # 精简发行版：字典外的字没有笔画/部首数据，逐字段打印只会得到一堆空格和「画」
        print(f"  {r['简体']}   未收录")
        print("─" * 78)
        print(f"  {r['注'].replace('**', '')}")
        print("─" * 78)
        return
    tag = "" if not r.get("_字典外") else "（字典外，实时判定）"
    if r.get("查字"):
        tag += f"（输入「{r['查字']}」，按简体「{r['简体']}」判）"
    print(f"  {r['简体']}   {r['读音']}{tag}")
    print("─" * 78)
    tb = r["繁体"]
    same = (tb == r["简体"])
    print(f"  简体 {r['简体']}  {r['简体笔画']} 画"
          f"{'   （繁简同形）' if same else f'    繁体 {tb}  {r["繁体笔画"]} 画'}")
    src = r.get("归部来源") or ""
    tail = "　※ 现代补位：康熙部首无物象，改按简体字形取部" if src == "现代补位" else ""
    print(f"  康熙笔画 {r['康熙笔画']} 画    部首 {r['部首']}（第{r['部首号']}部）{tail}")
    kx_rad = r.get("康熙部首") or ""
    if kx_rad and kx_rad != r["部首"]:
        print(f"  康熙部首 {kx_rad}（第{r.get('康熙部首号')}部，无物象，形法不可判）")
    wx = f"五行 {r['五行']}"
    if r.get("兼行"):
        wx += f"    兼行 {r['兼行']}（双属）"
    lv = r.get("级别") or ""
    lv_txt = {"一": "一级常用", "二": "二级常用"}.get(lv, "")
    lab = "音·低可靠" if r["判定"] == "音" else r["判定"]
    print(f"  {wx}    判定来源 {lab}" + (f"    {lv_txt}" if lv_txt else ""))
    if r["判定"] == "音":
        print("  · 低可靠度：该部首无可取物象、字义亦无据，此五行按韵母韵腹映射得出，"
              "同一韵腹的字必然同判，不是逐字判定。取名时可参考，但不宜作唯一依据——"
              "此类虚词、方位、模糊量词宜按字义与笔画取用")
    if r["判定"] == "数":
        print("  ⚠ 这是「数的五行」不是「字义的五行」：一–十 与同数异体字（两＝二）按河图数"
              "（《尚书大传》）判。与笔画数理（五格 1-2木/3-4火…）每个数字都不同，不可混用")
    if r["注"]:
        print(f"  注 {r['注']}")


def show_table(rows, limit=None):
    if not rows:
        print("无匹配。")
        return
    print(f"{bar('简',4)}{bar('级',3)}{bar('繁',4)}{'简画':>4}{'繁画':>5}{'康熙':>5}  "
          f"{bar('部首',6)}{bar('读音',12)}{bar('五行',7)}{bar('判定',6)}注")
    print("─" * 78)
    for r in rows[:limit] if limit else rows:
        rad_cell = r['部首'] + ('※' if r.get('归部来源') == '现代补位' else '')
        judge = '音*' if r['判定'] == '音' else r['判定']
        print(f"{bar(r['简体'],4)}{bar(r.get('级别') or '-',3)}{bar(r['繁体'],4)}{r['简体笔画']:>4}"
              f"{r['繁体笔画']:>5}{r['康熙笔画']:>5}  "
              f"{bar(rad_cell,6)}{bar(r['读音'],12)}"
              f"{bar(r['五行'] + ('·' + r['兼行'] if r.get('兼行') else ''), 7)}"
              f"{bar(judge,8)}  {r['注'][:32]}")
    if any(r.get("归部来源") == "现代补位" for r in (rows[:limit] if limit else rows)):
        print("※ 现代补位＝康熙部首无物象，已按简体字形取现代部首（用 --json 或逐字查看原康熙部）")
    if any(r['判定'] == '音·拒判' for r in (rows[:limit] if limit else rows)):
        print("音·拒判＝本包复核后明确不给结论（仅歹部 20、鬼部 12）。值留在表里只为可追溯，"
              "不要拿去起名")
    if any(r['判定'] == '音' for r in (rows[:limit] if limit else rows)):
        print("音* ＝音法低可靠度：部首无可取物象、字义无据，五行按韵母韵腹映射得出，"
              "同韵腹必同判，可参考不宜作唯一依据")
    n1 = sum(1 for r in rows if r.get("级别") == "一")
    n2 = sum(1 for r in rows if r.get("级别") == "二")
    dist = f"（一级 {n1}，二级 {n2}）" if (n1 or n2) else ""
    if limit and len(rows) > limit:
        print(f"…… 共 {len(rows)} 字{dist}，仅显示前 {limit} 字（--limit 调整）")
    else:
        print(f"共 {len(rows)} 字{dist}")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description="《常用汉字五行属性查询》——按字查五行与康熙笔画，或反查（支/干/肖/液 → 虫类 → 形 → 义 → 音）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="例：python chaxun.py 清 龙\n"
               "    python chaxun.py --bi 8 --wx 木\n"
               "    python chaxun.py --kx 12 --wx 水")
    ap.add_argument("chars", nargs="*", help="要查的字，可多个")
    ap.add_argument("--bi", type=int, help="按简体笔画反查")
    ap.add_argument("--kx", type=int, help="按康熙笔画反查（精确值）")
    ap.add_argument("--kxmax", type=int, help="按康熙笔画反查（≤N 画，即「N 画以内」）")
    ap.add_argument("--wx", choices=WUXING, help="按五行反查")
    ap.add_argument("--rule", help="按判定来源过滤：数/支/干/肖/液/虫/形/义/义·存疑/义·本包/义·转判/音/音·拒判")
    ap.add_argument("--lv", choices=["1", "2"], help="只出一级(1)或二级(2)常用字")
    ap.add_argument("--with-refuse", action="store_true",
                    help="反查时也列出「音·拒判」的字（默认隐藏：本包已明确不给结论，不宜入候选池）")
    ap.add_argument("--limit", type=int, default=60, help="反查时最多显示多少条（--json 不受此限）")
    ap.add_argument("--all", action="store_true", help="反查时不限条数")
    ap.add_argument("--json", action="store_true",
                    help="输出 JSON 到 stdout（全量，不含提示行；提示走 stderr）")
    ap.add_argument("--min-reliability", choices=["high", "mid", "low", "any"],
                    help="按可靠度下限过滤：high=只要部首物象/字书明文；mid=含本包立判；"
                         "low=含音法推值；any=全给。默认不过滤")
    a = ap.parse_args()

    rows = load()
    lim = None if a.all else a.limit

    # 按字查
    if a.chars:
        idx = {r["简体"]: r for r in rows}
        # 繁体 → 简体 反查索引：用户输「龍」「頡」「欽」这类繁体字很常见，
        # 而字典行里本来就有「繁体」列。命中就按对应简体行判，并注明这一跳；
        # 不做这一跳的话，明明有数据的字会被报成「未收录」。
        fan = {}
        for _r in rows:
            _t = _r.get("繁体") or ""
            if _t and _t != _r["简体"] and _t not in idx and _t not in fan:
                fan[_t] = _r
        out = []
        for ch in a.chars:
            r = idx.get(ch)
            if r is None and ch in fan:
                r = dict(fan[ch])
                r.pop("_字典外", None)
                r["查字"] = ch
                r["注"] = (f"按繁体「{ch}」查得简体「{r['简体']}」的判定｜" + (r["注"] or ""))
            if r is None:
                r = fallback(ch)
            out.append(r)
        if a.json:
            import json
            print(json.dumps([enrich(r) for r in out], ensure_ascii=False, indent=1))
        else:
            for r in out:
                show_detail(r)
        return 0 if all(r["五行"] for r in out) else 1

    # 反查
    sel = rows
    if a.bi is not None:
        sel = [r for r in sel if r["简体笔画"] == str(a.bi)]
    if a.kx is not None:
        sel = [r for r in sel if r["康熙笔画"] == str(a.kx)]
    if a.kxmax is not None:
        def _ki(r):
            try:
                return int(r["康熙笔画"])
            except (TypeError, ValueError):
                return 10 ** 6
        sel = [r for r in sel if _ki(r) <= a.kxmax]
    if a.wx:
        sel = [r for r in sel if r["五行"] == a.wx]
    if a.rule:
        sel = [r for r in sel if r["判定"] == a.rule]
    if a.lv:
        sel = [r for r in sel if r.get("级别") == ("一" if a.lv == "1" else "二")]

    # 可靠度下限：放在隐藏「音·拒判」之前做。none 档本就被这一层排掉，
    # 后面的隐藏计数才不会重复算一遍。
    if a.min_reliability:
        sel = [r for r in sel if rel_ok(r["判定"], a.min_reliability)]

    # 「音·拒判」是明确不给结论的一档，默认不进候选池；只为可追溯保留在表里。
    # 放在全部过滤之后做，隐藏数字才与筛后的结果集对得上。
    n_hidden_refuse = 0
    if not a.with_refuse and a.rule != "音·拒判":
        before = len(sel)
        sel = [r for r in sel if r["判定"] != "音·拒判"]
        n_hidden_refuse = before - len(sel)

    cond = []
    if a.bi is not None:
        cond.append(f"简体{a.bi}画")
    if a.kx is not None:
        cond.append(f"康熙{a.kx}画")
    if a.kxmax is not None:
        cond.append(f"康熙≤{a.kxmax}画")
    if a.wx:
        cond.append(f"五行{a.wx}")
    if a.rule:
        cond.append(f"判定{a.rule}")
    if a.lv:
        cond.append(f"{'一' if a.lv == '1' else '二'}级常用")
    if a.min_reliability and a.min_reliability != "any":
        cond.append(f"可靠度≥{a.min_reliability}")

    # --json 时 stdout 只许有 JSON：条件行和说明一律改走 stderr。
    # 原来这两行是直接 print 到 stdout 的，调用方 json.loads 会当场解析失败。
    stream = sys.stderr if a.json else sys.stdout
    print(f"条件：{'，'.join(cond) or '全部'}\n", file=stream)
    if not a.json:
        show_table(sel, lim)
    if n_hidden_refuse:
        print(f"※ 另有 {n_hidden_refuse} 字标「音·拒判」（本包复核后明确不给结论），"
              f"已默认隐藏；要看加 --with-refuse 或 --rule 音·拒判", file=stream)
    if a.json:
        import json
        print(json.dumps([enrich(r) for r in sel], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
