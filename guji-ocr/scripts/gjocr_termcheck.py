# -*- coding: utf-8 -*-
"""术语校核：对 OCR 输出做干支误认检测与术语密度评估。

只做判得准的事：
  干支误认 —— 非干支字夹在干支字中间必为误认，零猜测，给建议（不自动改）
  术语密度 —— 每千字命中几个术语，用来发现「这一页根本不是正文」（表格页、
              图版、乱码页），这类页术语密度会塌到零
不做的事：拿术语表去逐字改错。术语表永远不完备，缺一条就会误杀一个真词。
"""
import sys, re, os, json, argparse
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GZ = set(GAN) | set(ZHI)
GZ_EXT = GZ | set("已成卵王葵西末戍晨演中")

CONFUSE = {
    "已": ("己", "巳"), "成": ("戌",), "卵": ("卯",), "王": ("壬",),
    "葵": ("癸",), "西": ("酉",), "末": ("未",), "戍": ("戌",),
    "晨": ("辰",), "演": ("寅",), "中": ("申",),
}
ONE_SIDE_OK = {"已"}      # 「已」几乎不自成词，单侧相邻即可判


def clean(txt: str) -> str:
    txt = re.sub(r"^#.*$", "", txt, flags=re.M)
    txt = re.sub(r"^\[\[p\d+\]\].*$", "", txt, flags=re.M)
    txt = re.sub(r"〔[^〕]*〕", "", txt)        # 旧版中文标注
    txt = re.sub(r"[A-Za-z0-9|,.\s]", "", txt)  # 新版 ASCII 标注
    return re.sub(r"[^\u4e00-\u9fff]", "", txt)


def _suggest(pair: str) -> list[str]:
    out = []
    for i, ch in enumerate(pair):
        for alt in CONFUSE.get(ch, ()):
            cand = pair[:i] + alt + pair[i + 1:]
            if all(c in GZ for c in cand):
                out.append(alt)
    return sorted(set(out))


def ganzhi_scan(text: str) -> list[dict]:
    bad = []
    for m in re.finditer("[" + "".join(sorted(GZ_EXT)) + "]{2,}", text):
        s, start = m.group(0), m.start()
        if not any(ch in GZ for ch in s):
            continue
        for i, ch in enumerate(s):
            if ch not in CONFUSE:
                continue
            lft = s[i - 1] if i > 0 else ""
            rgt = s[i + 1] if i + 1 < len(s) else ""
            if lft == "而":
                continue
            if lft not in GZ and rgt not in GZ:
                continue
            if ch not in ONE_SIDE_OK and not (lft in GZ and rgt in GZ):
                continue
            pair = (lft + ch) if lft in GZ else (ch + rgt)
            tips = _suggest(pair)
            if not tips:
                continue
            if ch == "已" and len(tips) > 1:
                tips.sort(key=lambda t: 0 if (t == "己") == (lft not in ZHI) else 1)
            bad.append({"pos": start + i, "char": ch, "pair": pair,
                        "tips": tips,
                        "ctx": text[max(0, start + i - 10):start + i + 11]})
    return bad


def load_terms() -> dict:
    p = os.path.join(HERE, "terms.json")
    if not os.path.exists(p):
        return {}
    return json.load(open(p, encoding="utf-8"))["terms"]


def term_stats(text: str, terms: dict) -> dict:
    hit = Counter()
    for t in terms:
        if len(t) < 2:
            continue
        c = text.count(t)
        if c:
            hit[t] = c
    total = sum(hit.values())
    per_k = total / max(1.0, len(text) / 1000.0)
    return {"terms_found": len(hit), "hits": total,
            "per_kchar": round(per_k, 1), "top": hit.most_common(8)}


def report(path: str, terms: dict) -> dict:
    raw = open(path, encoding="utf-8", errors="replace").read()
    text = clean(raw)
    gz = ganzhi_scan(text)
    ts = term_stats(text, terms)
    # 页级：术语密度为 0 而字数不少的页，基本不是竖排正文
    pages, cur, curname = [], [], None
    for line in raw.splitlines():
        m = re.match(r"^\[\[p(\d+)\]\]", line)
        if m:
            if cur is not None:
                pages.append((curname, "".join(cur)))
            curname, cur = int(m.group(1)), []
        elif not line.startswith("#"):
            cur.append(clean(line))
    if cur is not None:
        pages.append((curname, "".join(cur)))
    odd = []
    for no, body in pages:
        if len(body) < 120:
            continue
        h = sum(body.count(t) for t in terms if len(t) >= 2)
        if h * 1000.0 / len(body) < 2.0:
            odd.append((no, len(body), h))
    return {"chars": len(text), "ganzhi": gz, "terms": ts,
            "low_term_pages": odd, "pages": len(pages)}


def main():
    ap = argparse.ArgumentParser(description="古籍 OCR 结果术语校核")
    ap.add_argument("txt", help="OCR 输出的 .txt 路径")
    ap.add_argument("--max", type=int, default=40, help="干支疑点最多列几条")
    ap.add_argument("--out", help="把干支疑点写成 tsv，便于逐条核")
    ap.add_argument("--learn", action="store_true",
                    help="导出本书专名异形候选（写 names/_cand/），非通用术语集")
    ap.add_argument("--dry", action="store_true",
                    help="按 names/<书>.json 试算替换，不写盘")
    ap.add_argument("--apply", action="store_true",
                    help="按 names/<书>.json 统一替换（自动备份 .bak）")
    ap.add_argument("--frame", metavar="框",
                    help="直查框架字频，□ 为通配，如 珞□子")
    ap.add_argument("--char", metavar="字",
                    help="列出该字全部上下文，验单字替换是否安全")
    a = ap.parse_args()
    if a.frame or a.char:
        from gjocr_names import inspect
        inspect(a.txt, frame=a.frame, char=a.char)
        return
    if a.dry or a.apply:
        from gjocr_names import apply_fix
        apply_fix(a.txt, dry=a.dry)
        return
    if a.learn:
        from gjocr_names import learn as names_learn, find_txts
        terms0 = load_terms()
        print("── 现状体检")
        for p in find_txts(a.txt):
            r0 = report(p, terms0)
            print("  %s" % os.path.basename(p))
            print("     术语命中 %d 词 %d 次，密度 %.1f 次/千字 ｜ 干支疑点 %d 处 ｜ 低密度页 %d 个"
                  % (r0["terms"]["terms_found"], r0["terms"]["hits"],
                     r0["terms"]["per_kchar"], len(r0["ganzhi"]),
                     len(r0["low_term_pages"])))
        print()
        names_learn(a.txt)
        return
    from gjocr_names import find_txts
    terms = load_terms()
    if not terms:
        raise SystemExit("找不到 terms.json，请与术语集一同安装")
    paths = find_txts(a.txt)
    for p in paths:
        if len(paths) > 1:
            print("══ %s" % os.path.basename(p))
        r = report(p, terms)
        print("字数 %d ｜ 页数 %d" % (r["chars"], r["pages"]))
        print("术语命中 %d 个不同词、共 %d 次，密度 %.1f 次/千字"
              % (r["terms"]["terms_found"], r["terms"]["hits"],
                 r["terms"]["per_kchar"]))
        print("最常见：" + "，".join("%s×%d" % (t, c) for t, c in r["terms"]["top"]))
        print()
        gz = r["ganzhi"]
        print("干支疑点 %d 处%s"
              % (len(gz), "（只列前 %d）" % a.max if len(gz) > a.max else ""))
        for b in gz[:a.max]:
            print("  %s → 疑为 %s ｜ %s"
                  % (b["char"], "/".join(b["tips"]), b["ctx"]))
        print()
        if a.out:
            out = a.out if len(paths) == 1 else \
                a.out.replace(".tsv", "") + "_" + str(paths.index(p) + 1) + ".tsv"
            with open(out, "w", encoding="utf-8") as f:
                f.write("pos\tchar\tsuggest\tpair\tcontext\n")
                for b in gz:
                    f.write("%d\t%s\t%s\t%s\t%s\n" % (
                        b["pos"], b["char"], "/".join(b["tips"]),
                        b["pair"], b["ctx"]))
            print("疑点已写 " + out)
        if r["low_term_pages"]:
            print("术语密度过低的页（多半不是竖排正文，勿采信）：")
            for no, n, h in r["low_term_pages"][:20]:
                print("  p%-4d %4d 字 命中 %d" % (no, n, h))
        else:
            print("无明显低密度页。")
        if len(paths) > 1 and p is not paths[-1]:
            print()


if __name__ == "__main__":
    main()
