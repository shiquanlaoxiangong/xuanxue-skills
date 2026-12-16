# -*- coding: utf-8 -*-
"""逐书专名表：从单本书的 OCR 结果里，导出「同一专名被识成什么样」，
人工确认后统一替换。

为什么不做成通用术语集：
  通用术语集只能收跨书共有的词。琭→璟、溯→湖 这类错认，只在某一本书里
  系统性发生，收进通用表会污染别的书（「湖」在别的书是真字）。所以按书
  建表，per-book 生效，互不干扰。一本书有多份 OCR 输出（分卷、不同引擎、
  不同版本）时共用一张表——判据是「本书该写什么」，与文件名无关。

三条判据，都只报不改：

  A 术语近似形（最硬）
    术语集里有正形 T，正文里出现只差 1–2 字的窗口 V。四道闸同时过才报：
      闸一 参照集剔除「论断套语」「现代术语」——那是句法搭配，高频当锚必爆；
      闸二 V 本身不是合法术语——两个都是真词就不是错认，是异形并存；
      闸三 方向对：正形 T 在本书基本不出现（n_want==0 或 n_want*4 < n_got）。
            正形比变体还多，说明变体是另一个真词；
      闸四 差异字是本书特有字：该字在本帖的字频占比，是全库别处的 5 倍以上，
            且不是虚词。错认造出来的字，本领域别处不用它。

  B 框架聚类
    同一上下文框架里出现多个互斥的字（□子賦：珠8／煉1／璞1／緣1…）。
    不判正形，只把「这一位置上互相打架的字」聚出来，低频者可疑。

  C 孤字高频
    本书高频、术语集里从不出现、且字频占比是全库别处 6 倍以上的字。
    抓「全书一律错」而术语集里没有正形锚的情况，交人工判。

用法：
  python scripts/gjocr_run.py --check 示例书 --learn     # 导出候选
  python scripts/gjocr_run.py --check 示例书 --dry       # 按 json 试算，不写盘
  python scripts/gjocr_run.py --check 示例书 --apply     # 按 json 替换（自动备份）
"""
import os
import re
import sys
import json
import time
import shutil
import argparse
from collections import Counter, defaultdict

from gjocr_paths import lib_root, names_dir, cand_dir, cache_dir, skip_dirs

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES_DIR = names_dir()
CAND_DIR = cand_dir()

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# 虚词、极高频功能字：既不能当差异字，也不能当专名候选
STOP = set(
    "的了之其而也不爲為为无無有以於于所則则者乎哉矣焉耳乃即若如故且亦皆"
    "悉咸凡但唯惟蓋盖或復复又更最甚尤益加雖虽已巳一二三四五六七八九十百千萬"
    "万亿上下中大小多少長长日月年時时天天地人陰阳陽神鬼生死吉凶禍祸福"
    "德刑沖冲合害生剋克旺衰強弱動静動靜進退來来去出入內外前後左右東西南"
    "此彼何是謂谓曰云綦兹玆爾尔吾我汝爾其或與与及並并同為焉哉耶邪歟欤"
)

# 不作为正形锚的术语类别
SKIP_CAT = {"论断套语", "现代术语"}

LONG = 4            # 术语长度 >= 4 才允许差 2 字
ANCHOR_CAP = 1200   # 锚字在正文里超过这个次数就没区分度
COVER_MIN = 0.60    # 变体字的「影子覆盖率」门槛

# 不用来当锚的字：虚词之外，再加一批「高频构词字」。用它们做锚会把
# 无关的词拉到一起——术语「童子」靠「子」做锚，会匹配到书名框架，
# 造出「童→琭」这种方向完全反过来的假候选。
ANCHOR_SKIP = STOP | set("子之年月日時人天地大小上下中主者所其")


def clean(txt: str, keep_break: bool = False) -> str:
    """去标注、去非汉字，只留正文汉字流。与 termcheck.clean 口径一致。

    keep_break=True 时保留换行为硬边界（用于 --frame/--char 直查）：清洗
    若把换行一并删掉，「李」行末与下行「同曰」会拼成「李同曰」这种不存在
    的人名，框架统计就出假阳性。
    """
    txt = txt.replace("\r\n", "\n").replace("\r", "\n")
    txt = re.sub(r"^#.*$", "", txt, flags=re.M)
    txt = re.sub(r"^\[\[p\d+\]\].*$", "", txt, flags=re.M)
    txt = re.sub(r"〔[^〕]*〕", "", txt)
    txt = re.sub(r"[A-Za-z0-9|,.]", "", txt)
    if keep_break:
        lines = (re.sub(r"[^\u4e00-\u9fff]", "", ln) for ln in txt.split("\n"))
        return "\n".join(lines)
    txt = re.sub(r"\s", "", txt)
    return re.sub(r"[^\u4e00-\u9fff]", "", txt)


def load_terms() -> dict:
    p = os.path.join(HERE, "terms.json")
    if not os.path.exists(p):
        return {}
    return json.load(open(p, encoding="utf-8"))["terms"]


def _find_all(text: str, sub: str, cap: int = 6000):
    out, i = [], 0
    while len(out) < cap:
        i = text.find(sub, i)
        if i < 0:
            break
        out.append(i)
        i += 1
    return out


def variants_of(refs, text: str, anchor_cap: int = ANCHOR_CAP):
    """对每个参照词逐字做锚，找正文里只差 <=k 字的窗口。

    只差 <=k 字 => 至少 1 字与参照词相同（k <= n-1），故逐字做锚是完备的。
    锚按该字在正文里的频次升序试：低频字区分度最高、匹配最少。
    """
    tcount = Counter(text)
    found = {}
    for ref in refs:
        n = len(ref)
        if n < 2:
            continue
        k = 2 if n >= LONG else 1
        for i in sorted(range(n), key=lambda j: tcount[ref[j]]):
            ch = ref[i]
            c = tcount[ch]
            if c == 0 or c > anchor_cap or ch in ANCHOR_SKIP:
                continue
            for p in _find_all(text, ch):
                s = p - i
                if s < 0 or s + n > len(text):
                    continue
                key = (s, n)
                if key in found:
                    continue
                got = text[s:s + n]
                if got == ref:
                    continue
                d = tuple(j for j in range(n) if got[j] != ref[j])
                if len(d) <= k:
                    found[key] = (got, ref, d)
    return found


def collect_a(text: str, terms: dict, base=None, base_total: int = 0) -> list:
    """判据 A：术语近似形 → 聚成「字对」，用覆盖率判是不是影子字。

    关键在覆盖率：变体字 c 在本书出现的全部次数里，有多大比例是落在
    「与术语正形只差一字」的框架内。比例接近 1，说明 c 在本书没有独立
    用法，只是另一个字的影子——这是错认的充分证据，不需要形态相似。

    反例据此自然死掉：「天祿←天干」的「祿」在本书另有 100 多次正常用法，
    覆盖率 0.17，不是影子；「變」195 次里只有 18 次对上「制化」，也不是。
    """
    tc = Counter(text)
    refs = sorted((t for t, info in terms.items()
                   if len(t) >= 2 and info.get("cat") not in SKIP_CAT),
                  key=len, reverse=True)
    found = variants_of(refs, text)

    ev = defaultdict(lambda: {"items": [], "wants": Counter(), "ctx": [],
                              "subs": Counter()})
    for (s, n), (got, ref, d) in found.items():
        for j in d:
            k = (ref[j], got[j])
            # 同一个字会被多个不同长度的窗口命中，必须按字符位置去重，
            # 否则覆盖率会算出 >1
            ev[k]["items"].append((s + j, got[:j] + "□" + got[j + 1:]))
            ev[k]["wants"][ref] += 1
            ev[k]["subs"][got] += 1
            if len(ev[k]["ctx"]) < 3:
                ev[k]["ctx"].append(text[max(0, s - 10):s + n + 10])

    cache = {}

    def cnt(s):
        if s not in cache:
            cache[s] = text.count(s)
        return cache[s]

    out = []
    for (want_ch, got_ch), e in ev.items():
        pos = set(p for p, _ in e["items"])
        frame_of = {}
        for p, fr in e["items"]:
            frame_of.setdefault(p, fr)
        frames = Counter(frame_of.values())
        n_ev = len(pos)
        c_got = tc[got_ch]
        if n_ev < 3 or c_got < 3:
            continue
        cover = n_ev / c_got
        if cover < COVER_MIN:              # 不是影子字：本书另有大量正常用法
            continue
        # 变体串若整段落在更长的合法术语之内，就不是独立单位，是跨词边界的
        # 产物。某二字词 130 次全在 B 书书名框架里，不当成「命宮」的错认。
        buried = 0
        for sub, c in e["subs"].items():
            hit = sum(cnt(T) for T in terms
                      if len(T) > len(sub) and sub in T)
            buried += min(c, hit)
        if buried >= n_ev * 0.8:
            continue
        out.append({
            "kind": "A", "want": want_ch, "got": got_ch,
            "n_ev": n_ev, "tc_got": c_got, "cover": round(cover, 2),
            "tc_want": tc.get(want_ch, 0),
            "frames": frames.most_common(5),
            "wants": [w for w, _ in e["wants"].most_common(3)],
            "ctx": e["ctx"],
            "str": "%s→%s" % (want_ch, got_ch),
            "n_got": n_ev, "n_want": tc.get(want_ch, 0),
            "diff": ["%s>%s" % (want_ch, got_ch)],
            "subs": e["subs"].most_common(3),
        })
    out.sort(key=lambda r: (-r["n_ev"], -r["cover"]))
    return out


def collect_b(text: str, min_tot: int = 4, min_other: int = 2,
              max_low: int = 10, top: int = 40) -> list:
    """判据 B：同一框架下的互斥字簇。不判正形，只聚冲突。

    「主形占优」这条自动排除了多义词框架：如「天□」下干5罡6羅5魁5醫5，
    主形 6 次只占 1/6，直接判为句法位置、不报。而「□瑩曰」下曇 70／县 6，
    主形八成，报。异形须 >= min_other 次：单次抖动没有系统性，替换风险
    大于收益，交给 --check 的疑字序处理。
    """
    tc = Counter(text)
    frames = defaultdict(Counter)
    for n in (3, 4, 5):
        for i in range(len(text) - n + 1):
            w = text[i:i + n]
            for j in range(n):
                frames[(n, j, w[:j] + "\x00" + w[j + 1:])][w[j]] += 1
    out = []
    for (n, j, tpl), cnt in frames.items():
        tot = sum(cnt.values())
        if tot < min_tot or len(cnt) < 2:
            continue
        main, mc = cnt.most_common(1)[0]
        if mc * 2 < tot:                       # 主形不占优 → 句法位置，不是专名
            continue
        others = [(c, k) for k, c in cnt.most_common()[1:]
                  if c >= min_other and c <= mc / 3
                  and tc[k] <= max_low and k not in STOP]
        if len(others) < 1:
            continue
        out.append({"kind": "B", "tpl": tpl.replace("\x00", "□"),
                    "main": main, "main_n": mc, "tot": tot,
                    "others": others,
                    "want": main, "got": tpl.replace("\x00", ""),
                    "n_got": mc, "n_want": tot - mc, "diff": [], "ctx": []})
    out.sort(key=lambda r: (-r["tot"], -r["main_n"]))
    return out[:top]


def frame_scan(text: str, pattern: str, topn: int = 12) -> list:
    """直查指定框架下的字频分布。□ 是通配位。
    例：--frame 珞□子  → 每个「珞?子」的中间字各出现几次。
    """
    slots = [i for i, ch in enumerate(pattern) if ch == "□"]
    if not slots:
        raise SystemExit("框架里要用 □ 标出通配位，例如 珞□子")
    rx = re.compile("^" + "".join("[^\n]" if ch == "□" else re.escape(ch)
                                  for ch in pattern) + "$")
    n = len(pattern)
    cnt = Counter()
    for i in range(len(text) - n + 1):
        w = text[i:i + n]
        if rx.match(w):
            cnt[w] += 1
    res = []
    for w, c in cnt.most_common(topn):
        res.append({"word": w, "n": c,
                    "slot": "".join(w[i] for i in slots)})
    return res


def collect_c(text: str, terms: dict, base=None, base_total: int = 0,
              min_f: int = 8, ratio_min: float = 6.0) -> list:
    """判据 C：孤字高频。本书特有、术语集不用、全库别处罕见。"""
    tc = Counter(text)
    inside = Counter()
    for t in terms:
        inside.update(t)
    total = max(1, len(text))
    out = []
    for ch, c in tc.items():
        if c < min_f or ch in STOP or inside.get(ch, 0) >= 6:
            continue
        if base and base_total:
            b = base.get(ch, 0)
            r = 99.0 if b == 0 else (c / total) / (b / base_total)
            if r < ratio_min:
                continue
        else:
            r = 0
        out.append({"kind": "C", "got": ch, "want": "", "n_got": c,
                    "n_want": 0, "diff": [], "ctx": [],
                    "ratio": [round(r, 1)]})
    out.sort(key=lambda r: -r["n_got"])
    return out


def base_freq(exclude: set, root: str | None = None) -> tuple:
    """全库字频基准（排除本书各文件），判「这个字是不是本书特有」。

    缓存带 root 指纹：换了库必须重算。这条不做，拿着 A 库的基准去判 B 库，
    rare_ratio 会整体失真，而且没有任何报错——发布后最隐蔽的一类错。
    """
    root = lib_root(root)
    cache = os.path.join(cache_dir(), "_base_freq.json")
    if os.path.exists(cache):
        try:
            d = json.load(open(cache, encoding="utf-8"))
            if os.path.abspath(d.get("root", "")) == root:
                return Counter(d["freq"]), d["total"]
        except Exception:
            pass
    skip = set(os.path.abspath(p) for p in exclude)
    freq, total = Counter(), 0
    for dp, dn, fn in os.walk(root):
        if any(k in dp for k in ("_tools", "_backup", "_evidence")):
            continue
        for f in fn:
            if not f.endswith(".txt"):
                continue
            p = os.path.join(dp, f)
            if os.path.abspath(p) in skip or "万年书" in p:
                continue
            try:
                s = clean(open(p, encoding="utf-8", errors="replace").read())
            except Exception:
                continue
            freq.update(s)
            total += len(s)
    json.dump({"root": root, "freq": dict(freq), "total": total},
              open(cache, "w", encoding="utf-8"), ensure_ascii=False)
    return freq, total


def _clean_key(s: str) -> str:
    s = re.sub(r"\.txt$", "", os.path.basename(s))
    s = re.sub(r"_\d{5,}", "", s)
    s = re.sub(r"_[卷册第][上下中一二三四五六七八九十\d]*", "", s)
    s = re.sub(r"_\d+页$", "", s)
    return s or "未命名"


def find_txts(book: str, root: str | None = None) -> list:
    """一本书可能有多份 OCR 输出（分卷、不同引擎、不同版本）。
    专名表按「书」生效，不是按文件，所以一次把同书全部 txt 都收进来。"""
    if os.path.exists(book):
        return [book]
    root = lib_root(root)
    if not os.path.isdir(root):
        raise SystemExit("书库目录不存在：%s\n用 --root 或环境变量 GJOCR_LIB 指定" % root)
    hits = []
    for dp, dn, fn in os.walk(root):
        if any(k in dp for k in skip_dirs()):
            continue
        for f in fn:
            if f.endswith(".txt") and book in f:
                hits.append(os.path.join(dp, f))
    if not hits:
        raise SystemExit("在 %s 下找不到含「%s」的 txt" % (root, book))
    if len(hits) > 8:
        raise SystemExit("「%s」匹配到 %d 个文件，太泛，请给更具体的书名：\n  %s"
                         % (book, len(hits), "\n  ".join(hits[:10])))
    return sorted(hits)


def learn(book: str, quiet: bool = False) -> str:
    paths = find_txts(book)
    key = book if (not os.path.exists(book) and not book.endswith(".txt")) \
        else _clean_key(paths[0])
    os.makedirs(CAND_DIR, exist_ok=True)
    terms = load_terms()
    if not terms:
        raise SystemExit("找不到 terms.json")

    try:
        bf, bt = base_freq(set(paths))
    except Exception:
        bf, bt = None, 0

    # 字频基准来自「书库里除本书以外的 txt」。书库只有这一本书时基准为空，
    # 所有出现 3 次以上的字都会被判成「本书特有」，A/C 两类判据噪声爆炸。
    # 这种时候不能装没事，必须明确降级——否则用户会以为工具不准。
    if bt < 50000 and not quiet:
        print("⚠ 字频基准仅 %d 字（%s 下除本书外的 txt 太少）。" % (bt, lib_root()))
        print("  「本书特有」一列整体失真，A 类与 C 类不可信。")
        print("  请优先看 B 类「框架冲突」，并配合 --frame / --char 人工核。")
        print("  要修基准：把同领域的其他 OCR 结果放进书库，或设 GJOCR_LIB 指向它。")
        print()

    raw_all = []
    for p in paths:
        text = clean(open(p, encoding="utf-8", errors="replace").read())
        fname = os.path.basename(p)
        block = collect_a(text, terms, bf, bt) + \
            collect_b(text) + \
            collect_c(text, terms, bf, bt)
        for r in block:
            r["file"] = fname
            r["chars"] = len(text)
        raw_all.append((fname, len(text), block))

    def mkey(r):
        if r["kind"] == "A":
            return ("A", r["want"], r["got"])
        if r["kind"] == "B":
            return ("B", r["tpl"], r["main"])
        return ("C", r["got"])

    merged, order = {}, []
    for fname, nchars, rows in raw_all:
        for r in rows:
            k = mkey(r)
            if k not in merged:
                r["files"] = [fname]
                merged[k] = r
                order.append(k)
                continue
            m = merged[k]
            m["files"].append(fname)
            m["ctx"] = (m["ctx"] + r["ctx"])[:4]
            if r["kind"] == "A":
                m["n_ev"] += r["n_ev"]
                m["tc_got"] += r["tc_got"]
                m["cover"] = round(m["n_ev"] / max(1, m["tc_got"]), 2)
                m["n_got"] = m["n_ev"]
            elif r["kind"] == "B":
                m["main_n"] += r["main_n"]
                m["tot"] += r["tot"]
            else:
                m["n_got"] += r["n_got"]
    rows = [merged[k] for k in order]
    rank = {"A": 0, "B": 1, "C": 2}
    rows.sort(key=lambda r: (rank[r["kind"]],
                             -r.get("n_ev", r.get("n_got", 0))))

    out_tsv = os.path.join(CAND_DIR, key + ".tsv")
    with open(out_tsv, "w", encoding="utf-8") as f:
        f.write("kind\twant\tgot\tn\tm\tscore\tnote\tfiles\tctx\n")
        for r in rows:
            if r["kind"] == "A":
                note = " ".join("%s×%d" % (t, c) for t, c in r["frames"])
                f.write("A\t%s\t%s\t%d\t%d\t%.2f\t%s\t%s\t%s\n" % (
                    r["want"], r["got"], r["n_ev"], r["tc_got"], r["cover"],
                    note, ",".join(r["files"]), " ／ ".join(r["ctx"][:2])))
            elif r["kind"] == "B":
                note = "异：" + " ".join("%s%d" % (k, c) for c, k in r["others"])
                f.write("B\t%s\t%s\t%d\t%d\t%.2f\t%s\t%s\t\n" % (
                    r["main"], r["tpl"], r["main_n"], r["tot"],
                    r["main_n"] / max(1, r["tot"]), note,
                    ",".join(r["files"])))
            else:
                f.write("C\t\t%s\t%d\t0\t%.0f\t\t%s\t\n" % (
                    r["got"], r["n_got"], r["ratio"][0], ",".join(r["files"])))

    if not quiet:
        A = [r for r in rows if r["kind"] == "A"]
        B = [r for r in rows if r["kind"] == "B"]
        C = [r for r in rows if r["kind"] == "C"]
        print("书：%s ｜ 文件 %d 个 ｜ 正文合计 %d 字 ｜ 术语 %d 条"
              % (key, len(paths), sum(n for _, n, _ in raw_all), len(terms)))
        for fname, n, _ in raw_all:
            print("   %-40s %6d 字" % (fname, n))
        print()
        print("A 类 字对 %d 个 —— 错字在本书没有独立用法（覆盖率≈1）" % len(A))
        print("   %-4s %-4s %-6s %-6s %-5s %s" %
              ("正", "错", "证据", "错字总数", "覆盖率", "所处框架"))
        for r in A[:40]:
            print("   %-4s %-4s %-6d %-6d %-5.2f %s"
                  % (r["want"], r["got"], r["n_ev"], r["tc_got"], r["cover"],
                     " ".join("%s×%d" % (t, c) for t, c in r["frames"][:3])))
        if len(A) > 40:
            print("   ……另有 %d 个，见 tsv" % (len(A) - 40))
        print()
        print("B 类 框架冲突 %d 组 —— 同一位置互相打架的字（正形=主形）" % len(B))
        for r in B[:30]:
            print("   %-12s 主 %s %d/%d ｜ 异 %s"
                  % (r["tpl"], r["main"], r["main_n"], r["tot"],
                     " ".join("%s%d" % (k, c) for c, k in r["others"])))
        print()
        print("C 类 孤字高频 %d 个 —— 术语集不用、本书特有" % len(C))
        print("   " + "  ".join("%s×%d(%.0f)" % (r["got"], r["n_got"], r["ratio"][0])
                               for r in C[:50]))
        print()
        print("候选表：%s" % out_tsv)
        print("确认后写 %s，再跑 --dry / --apply"
              % os.path.join(NAMES_DIR, key + ".json"))
    return out_tsv


def find_spec(book: str, paths: list):
    """找这本书的专名表。表名可能比命令行给的书名短（『A书』对
    『A书赋注.txt』），按前缀互相包含匹配。"""
    if not os.path.isdir(NAMES_DIR):
        return None, None
    keys = []
    if not os.path.exists(book) and not book.endswith(".txt"):
        keys.append(book)
    keys.append(_clean_key(paths[0]))
    for p in paths[1:]:
        keys.append(_clean_key(p))
    for f in sorted(os.listdir(NAMES_DIR)):
        if not f.endswith(".json"):
            continue
        base = f[:-5]
        for k in keys:
            if base == k or base.startswith(k) or k.startswith(base):
                return os.path.join(NAMES_DIR, f), base
    return None, None


def apply_fix(book: str, dry: bool = True) -> None:
    paths = find_txts(book)
    jf, key = find_spec(book, paths)
    if not jf:
        guess = book if not os.path.exists(book) else _clean_key(paths[0])
        raise SystemExit("找不到专名表 %s，先跑 --learn 并人工确认"
                         % os.path.join(NAMES_DIR, guess + ".json"))
    spec = json.load(open(jf, encoding="utf-8"))
    fixes = [f for f in spec.get("fix", [])
             if f.get("want") and (f.get("got") or f.get("re"))]
    if not fixes:
        raise SystemExit("%s 里没有 fix 条目" % jf)

    only = spec.get("files")
    if only:
        # find_txts 是按「文件名含书名」找的，收不全同书的不同版本：
        # 四库文澜阁抄本的文件名里没有书名那三个字，就会被漏掉。
        # files 清单是人工确认过的权威名单，这里按名单补位——
        # 名字在清单里、find_txts 没找到的，回到书库按文件名再找一次。
        by_name = {os.path.basename(p): p for p in paths}
        missing = [n for n in only if n not in by_name]
        if missing:
            base = lib_root()
            for dp, _, fn in os.walk(base):
                if "_backup" in dp or "_tools" in dp:
                    continue
                for f in fn:
                    if f in missing and os.sep + "text" in dp:
                        by_name[f] = os.path.join(dp, f)
        picked = [by_name[n] for n in only if n in by_name]
        paths = picked or paths

    # 不排序：数组顺序就是语义（先修「于→子」，再修无前缀尾部，最后补前缀）
    tot_bad = 0
    for p in paths:
        # newline="" 是必须的：Windows 下默认会把 \n 写回成 \r\n，
        # 一千多个换行就让文件凭空胖 1 KB，这是静默损坏。
        with open(p, encoding="utf-8", errors="replace", newline="") as fh:
            raw = fh.read()
        # 保护词先遮住：元/玄、巳/已、祿/禄 这类是底本用字差异，改了就是毁底本
        slots = []
        for i, w in enumerate(spec.get("protect", [])):
            if w in raw:
                tok = "\x01%d\x02" % i
                slots.append((tok, w))
                raw = raw.replace(w, tok)
        log = []
        for f in fixes:
            if f.get("re"):
                pat = re.compile(f["re"])
                want = f["want"]
                n = [0]

                def _rep(m, _n=n, _w=want):
                    if m.group(0) != _w:      # 幂等命中不计入：已成正确形的不算改过
                        _n[0] += 1
                    return _w
                raw = pat.sub(_rep, raw)
                n = n[0]
                label = f["re"]
            else:
                n = raw.count(f["got"])
                if n:
                    raw = raw.replace(f["got"], f["want"])
                label = f["got"]
            log.append((label, f["want"], n, f.get("n_got", 0), f.get("why", "")))
        for tok, w in slots:
            raw = raw.replace(tok, w)

        print("── %s" % os.path.basename(p))
        if dry:
            print("   [dry-run] 未写盘")
        else:
            bak = p + ".bak"
            if os.path.exists(bak):
                bak = p + ".%s.bak" % time.strftime("%Y%m%d%H%M")
            shutil.copy2(p, bak)
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(raw)
            print("   已写回，备份 %s" % os.path.basename(bak))
        for label, want, n, expect, why in log:
            if not n:
                continue
            flag = ""
            if expect and n != expect:
                flag = "  ⚠ 实际 %d，登记 %d" % (n, expect)
                tot_bad += 1
            print("   %-12s → %-8s %3d 次%s  %s" % (label, want, n, flag, why))
    if tot_bad:
        print("\n⚠ %d 条次数与登记不符：保护词挡住、或口径不同。逐条核。" % tot_bad)


def char_scan(text: str, ch: str, width: int = 6, topn: int = 40) -> list:
    """列出某个字在全书的所有出现上下文，用来判定单字替换安不安全。
    若该字的全部出现都落在同一个专名框架里，替换就是安全的。
    """
    res = []
    for i, c in enumerate(text):
        if c != ch:
            continue
        a = max(0, i - width)
        b = min(len(text), i + width + 1)
        ls = text.rfind("\n", a, i)          # 上下文不跨行，否则拼接的假词会误导
        le = text.find("\n", i, b)
        if ls >= 0:
            a = ls + 1
        if le >= 0:
            b = le
        res.append(text[a:b])
    cnt = Counter(res)
    return [{"ctx": k, "n": v} for k, v in cnt.most_common(topn)], len(res)


def inspect(book: str, frame: str | None = None, char: str | None = None) -> None:
    """直查：框架字频 / 单字上下文全览。只读，不改任何东西。

    单独抽出来是因为 termcheck 的 --check 入口也要用，两处各写一遍必然走偏。
    """
    paths = find_txts(book)
    texts = [clean(open(p, encoding="utf-8", errors="replace").read(),
                   keep_break=True) for p in paths]
    if frame:
        print("书：%s ｜ 正文 %d 字 ｜ 框架 %s"
              % (book, sum(len(t) for t in texts), frame))
        agg = Counter()
        for t in texts:                    # 逐文件统计再合并，避免跨文件黏连
            for r in frame_scan(t, frame, topn=200):
                agg[r["word"]] += r["n"]
        for w, n in agg.most_common(20):
            print("   %-10s %4d 次" % (w, n))
        print("   合计 %d" % sum(agg.values()))
        return
    agg = Counter()
    for t in texts:
        rows, total = char_scan(t, char)
        for r in rows:
            agg[r["ctx"]] += r["n"]
    print("书：%s ｜ 「%s」共 %d 次 ｜ %d 种上下文"
          % (book, char, sum(agg.values()), len(agg)))
    for k, v in agg.most_common(40):
        print("   %-16s ×%d" % (k, v))


def main():
    ap = argparse.ArgumentParser(description="逐书专名表：导出异形候选 / 直查 / 统一替换")
    ap.add_argument("--book", required=True, help="书名或 txt 路径")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--learn", action="store_true", help="导出候选表")
    g.add_argument("--frame", metavar="框", help="直查框架字频，□ 为通配，如 珞□子")
    g.add_argument("--char", metavar="字", help="列出该字全部上下文，验单字替换是否安全")
    g.add_argument("--apply", action="store_true", help="按 names/<书>.json 替换")
    g.add_argument("--dry", action="store_true", help="按 json 试算，不写盘")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if a.learn:
        learn(a.book, a.quiet)
    elif a.frame or a.char:
        inspect(a.book, frame=a.frame, char=a.char)
    elif a.apply:
        apply_fix(a.book, dry=False)
    else:
        apply_fix(a.book, dry=True)


if __name__ == "__main__":
    main()
