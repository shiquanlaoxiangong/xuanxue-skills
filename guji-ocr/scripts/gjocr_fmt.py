#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""排版读本：把 gjocr 的逐列文本排成可读段落（OCR 之后的独立一层）。

边界（先读）
    本脚本只做「不猜字」的排版：
      四柱行单独成行 + 逗号句号；
      每个带「干支+運中/運末」的大运另起一段，段末加句号；
      其余文字（命局分析）并成一段；
      版心、书耳、页脚不混进正文，单列在页末；
      可选繁转简（opencc t2s，逐字映射，不做异体归并）。
    它不做的：
      全文断句与标点——机器没有可靠句法依据，硬加就是拿猜的标点冒充校点本；
      猜补模糊字、异体改字——看不清就留〔缺·列K〕，回原图核；
      识别纠错——那是 OCR 层与专名表的事，排版层一个字都不改。
    内置「字符对齐闸」：输出正文去掉标点和空白后，必须与输入列文本逐字相同，
    不等即报错（打印页号与首个差异位置），防止排版环节偷偷改字。

用法
    python gjocr_fmt.py --jsonl <stem>.jsonl --out 读本.txt [--simplify] [--clean]
    python gjocr_fmt.py --book <PDF路径或书名片段> [--out 读本.txt]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
SEQ = {GAN[i % 10] + ZHI[i % 12] for i in range(60)}

# 形近误字只在天干位/地支位各归各的一侧，且归完必须是合法六十甲子（零猜测）
GAN_FIX = {"已": "己", "巳": "己", "己": "己", "戍": "戊", "成": "戊", "戊": "戊"}
ZHI_FIX = {"已": "巳", "巳": "巳", "己": "巳", "成": "戌", "戍": "戌", "戌": "戌", "中": "申"}


def norm_pair(a: str, b: str):
    a2 = GAN_FIX.get(a, a)
    b2 = ZHI_FIX.get(b, b)
    if a2 + b2 in SEQ:
        return a2 + b2
    return None


_BAZI = re.compile(
    r"([甲乙丙丁戊己庚辛壬癸已巳戍成])([子丑寅卯辰巳午未申酉戌亥已巳己成戍中])年"
    r"([甲乙丙丁戊己庚辛壬癸已巳戍成])([子丑寅卯辰巳午未申酉戌亥已巳己成戍中])月"
    r"([甲乙丙丁戊己庚辛壬癸已巳戍成])([子丑寅卯辰巳午未申酉戌亥已巳己成戍中])日"
    r"([甲乙丙丁戊己庚辛壬癸已巳戍成])([子丑寅卯辰巳午未申酉戌亥已巳己成戍中])"
    r"([時时持特])"
)
# 大运段标：干支 + 運/连/运 + 中/末。干位混入已巳（OCR 常把己认成已/巳）
_YUN = re.compile(r"([%s已巳])([%s中])[運运連连][中末]" % (GAN, ZHI))

# 清洗规则（--clean，F 书式版式：书耳碎片、页脚）
_DROP_EXACT = re.compile(r"^[子乎平]?\s*[遺遗]?\s*[書书]$")
_FOOTER = re.compile(r"第\s*[0-9０-９一二三四五六七八九十]+\s*[輯辑]|子平[遺遗][書书][·•]")
_SHUER = re.compile(r"子?[乎平习不][平]?[遺遗][書书][曰人入二一二]?")
_SHUER_INLINE = re.compile(r"(?:子[乎平习]?[遺遗][書书]|子[乎平][遺遗][书書]|子平遗书)")
# 版心书名被切开后，「遺書」二字可能落在正文流里、紧贴在大运标前（如「乙酉遺書運中」）
_SHUER_SPLIT = re.compile(r"(?<=[\u4e00-\u9fff])[遺遗][書书](?=[運运連连])")
_TAIL = re.compile(r"[^\u4e00-\u9fff]+$")

_PUNCT = set("，。、；：？！,.;:?!「」『』（）()《》〈〉“”‘’\"'·—…- \t\r\n")


def _han(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", s)


def _clean_col(t: str):
    """返回 (kind, text)：kind ∈ text / footer / drop。"""
    s = t.strip()
    if not s:
        return "drop", ""
    if _DROP_EXACT.match(s):
        return "footer", s
    s = _SHUER_INLINE.sub("", s).strip()
    s = _SHUER_SPLIT.sub("", s).strip()
    s = re.sub(r"\s{2,}", " ", s)
    han = _han(s)
    if not han:
        return "drop", ""
    if _SHUER.match(s) and len(han) <= 7:
        return "footer", s
    if _FOOTER.search(s) and len(han) < 18:
        return "footer", s
    s = _TAIL.sub("", s).strip()
    if not _han(s):
        return "drop", ""
    return "text", s


def _bazi_hits(stream: str):
    """找流里所有通过六十甲子校验的四柱串，返回 [(start, end, 四柱列表, 时字)]。"""
    hits = []
    last_end = 0
    for m in _BAZI.finditer(stream):
        if m.start() < last_end:
            continue
        ps = []
        ok = True
        for i in range(0, 8, 2):
            p = norm_pair(m.group(i + 1), m.group(i + 2))
            if not p:
                ok = False
                break
            ps.append(p)
        if ok:
            hits.append((m.start(), m.end(), ps, m.group(9)))
            last_end = m.end()
    return hits


def _paragraphs(stream: str, simp: bool):
    """把一个页段的正文流切成 [(kind, text)]，kind ∈ bazi / body。

    返回 (段落列表, 期望源串)。期望源串＝只做了「四柱干支归一」的原文，
    供对齐闸比对：排版只许加标点与段界，除此之外多改一个字都算失败。
    """
    out = []
    rebuilt = []
    pos = 0
    hits = _bazi_hits(stream)

    def body_chunk(text: str):
        text = text.strip()
        if not text:
            return
        marks = [m.start() for m in _YUN.finditer(text)]
        if not marks:
            out.append(("body", text))
            return
        if marks[0] > 0:
            out.append(("body", text[:marks[0]].strip()))
        elif marks[0] == 0:
            pass
        for i, s in enumerate(marks):
            e = marks[i + 1] if i + 1 < len(marks) else len(text)
            seg = text[s:e].strip()
            if seg:
                if seg[-1] not in "。！？":
                    seg += "。"
                out.append(("body", seg))

    for s, e, ps, tz in hits:
        pre = stream[pos:s].strip()
        if pre:
            body_chunk(pre)
        hour = "时" if simp else ("時" if tz in "時时" else "時")
        line = "%s年，%s月，%s日，%s%s。" % (ps[0], ps[1], ps[2], ps[3], hour)
        out.append(("bazi", line))
        rebuilt.append(stream[pos:s])
        rebuilt.append(line)
        pos = e
    body_chunk(stream[pos:])
    rebuilt.append(stream[pos:])
    return out, "".join(rebuilt)


def _gate_norm(s: str) -> str:
    s = re.sub(r"〔[^〕]*〕", "", s)
    return "".join(ch for ch in s if ch not in _PUNCT and not ch.isspace())


def format_records(recs, simplify=False, clean=False, min_col_score=0.60,
                   show_margin=True):
    cc = None
    if simplify:
        try:
            import opencc
        except ImportError:
            raise SystemExit("--simplify 需要 opencc：当前解释器 %s 未安装（pip install opencc-python-reimplemented）"
                             % sys.executable)
        cc = opencc.OpenCC("t2s")

    pages = []
    stats = {"pages": 0, "paras": 0, "yun_paras": 0, "bazi": 0,
             "missing_cols": 0, "gate_bad": 0, "gate_detail": []}

    for r in sorted(recs, key=lambda x: x["page"]):
        pno = r["page"]
        stream_parts = []
        margin_rows, footer_rows = [], []
        for ci, c in enumerate(r.get("cols", []), 1):
            kind = c.get("kind", "text")
            txt = (c.get("text") or "").strip()
            if kind == "margin":
                if txt:
                    margin_rows.append("〔版心·列%d〕%s" % (ci, txt))
                continue
            if not txt:
                continue
            if c.get("score", 1.0) < min_col_score:
                stats["missing_cols"] += 1
                stream_parts.append("〔缺·列%d〕" % ci)
                continue
            k2, s2 = ("text", txt)
            if clean:
                k2, s2 = _clean_col(txt)
                if k2 == "footer":
                    footer_rows.append("〔页脚〕" + s2)
                    continue
                if k2 == "drop":
                    continue
            stream_parts.append(s2)

        stream = "".join(stream_parts)
        if clean:
            # 列已拼成流，此时才能看出「遗书」夹在正文与大运标之间
            stream = _SHUER_SPLIT.sub("", stream)

        paras, expected = _paragraphs(stream, simplify)
        out_paras = []
        for kind, t in paras:
            if cc is not None:
                t = cc.convert(t)
            out_paras.append(t)
            if kind == "bazi":
                stats["bazi"] += 1
            elif _YUN.match(t):
                stats["yun_paras"] += 1

        # 字符对齐闸：只许加标点与段界（外加四柱干支归一，已并入 expected），不许改字
        if cc is not None:
            src_cmp = _gate_norm(cc.convert(expected))
            out_cmp = _gate_norm("".join(out_paras))
        else:
            src_cmp = _gate_norm(expected)
            out_cmp = _gate_norm("".join(out_paras))
        if src_cmp != out_cmp:
            stats["gate_bad"] += 1
            i = next((k for k in range(min(len(src_cmp), len(out_cmp)))
                      if src_cmp[k] != out_cmp[k]), min(len(src_cmp), len(out_cmp)))
            stats["gate_detail"].append({
                "page": pno, "edit_at": i,
                "src": src_cmp[max(0, i - 6):i + 10],
                "out": out_cmp[max(0, i - 6):i + 10],
            })

        block = "--- 【第%d页】 ---\n%s" % (pno, "\n\n".join(out_paras))
        tail = (margin_rows if show_margin else []) + footer_rows
        if tail:
            block += "\n\n" + "\n".join(tail)
        pages.append(block)
        stats["pages"] += 1
        stats["paras"] += len(out_paras)

    return "\n\n".join(pages) + "\n", stats


def _resolve_jsonl(book: str):
    if os.path.exists(book):
        stem = os.path.splitext(os.path.basename(book))[0]
        p = os.path.join(os.path.dirname(os.path.abspath(book)), "text", stem + ".jsonl")
        if os.path.exists(p):
            return p
        if book.endswith(".jsonl"):
            return book
        raise SystemExit("找不到 OCR 结果：%s（先跑 gjocr_run.py --book）" % p)
    bases = [os.getcwd()]
    lib = os.environ.get("GJOCR_LIB")
    if lib:
        bases.append(lib)
    for base in bases:
        for dp, _, fn in os.walk(base):
            for f in fn:
                if f.endswith(".jsonl") and book in f and f != book:
                    return os.path.join(dp, f)
    raise SystemExit("找不到书名片段对应的 .jsonl：%s" % book)


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="gjocr_fmt", description="gjocr 排版读本（只加标点与段界，不改字）")
    ap.add_argument("--jsonl", help="gjocr 输出的 <stem>.jsonl")
    ap.add_argument("--book", help="PDF 路径或书名片段，自动找同目录 text/<stem>.jsonl")
    ap.add_argument("--out", help="输出 txt；默认写在 jsonl 旁 <stem>.排版读本.txt")
    ap.add_argument("--simplify", action="store_true", help="繁转简（opencc t2s，需已装 opencc）")
    ap.add_argument("--clean", action="store_true", help="清书耳/页脚碎片（F 书式版式），清出的单列页末")
    ap.add_argument("--no-margin", action="store_true", help="页末不列版心/书耳列")
    ap.add_argument("--min-col-score", type=float, default=0.60, help="列分低于此值留〔缺·列K〕，不回填")
    ap.add_argument("--pages", help="只排指定页区间，如 1-3；小样先验对齐闸")
    a = ap.parse_args(argv)
    src = a.jsonl or (_resolve_jsonl(a.book) if a.book else None)
    if not src:
        ap.print_help()
        return 0
    if a.out:
        out = a.out
    elif src.endswith(".jsonl"):
        out = src[:-len(".jsonl")] + ".排版读本.txt"
    else:
        out = src + ".读本.txt"
    recs = [json.loads(l) for l in open(src, encoding="utf-8") if l.strip()]
    if a.pages:
        s, e = (a.pages.split("-", 1) + [a.pages])[:2] if "-" in a.pages else (a.pages, a.pages)
        recs = [r for r in recs if int(s) <= r["page"] <= int(e)]
    text, st = format_records(recs, simplify=a.simplify, clean=a.clean,
                              min_col_score=a.min_col_score,
                              show_margin=not a.no_margin)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("已写 %s" % out)
    print("页 %d｜段 %d（四柱行 %d，大运段 %d）｜缺列 %d｜对齐闸失败 %d"
          % (st["pages"], st["paras"], st["bazi"], st["yun_paras"],
             st["missing_cols"], st["gate_bad"]))
    for d in st["gate_detail"][:10]:
        print("  [闸] 第%d页 pos=%d 源…%s… 出…%s…" % (d["page"], d["edit_at"], d["src"], d["out"]))
    return 1 if st["gate_bad"] else 0


if __name__ == "__main__":
    sys.exit(main())
