#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""排版读本 <-> 标点层 之间的两个转换（断句标点线的首尾两步）。

    # 1) 排版读本 → 分段 jsonl（段 id / 页 / 文体 / 去标点原文）
    python gjocr_segments.py split  --fmt 排版读本.txt --out segments.jsonl [--id-prefix S]

    # 2) 标点层 jsonl → 标点读本 txt（按读本的段落位置回填，逐段校验原文与页号）
    python gjocr_segments.py backfill --fmt 排版读本.txt --punc refined.jsonl --out 标点读本.txt

约定：
- 排版读本里 `--- 【第N页】 ---` 是页头；空行、以 `〔` 开头的占位行、
  四柱行（形如 `庚午年，戊寅月，…`）不进标点层，backfill 时原样保留。
- split 去掉的字符集与 gjocr_punc 对齐：`[，。、；：？！,.;:?\s]`。
- backfill 比对原文时，允许两边同为「版心标题碎片」（与 gjocr_refine --clean-titles
  同一正则），其余必须逐字相同，否则报错退出 1。
"""

import argparse
import json
import re
import sys

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
HDR = re.compile(r"^--- 【第(\d+)页】 ---$")
BAZI = re.compile(r"^[%s]?[%s]?年[，,]" % (GAN, ZHI))
YUN = re.compile(r"^[%s已巳一等][%s中][運运連连][中末半]" % (GAN, ZHI))
PUNC = re.compile(r"[，。、；：？！,.;:?\s]")
TITLE = re.compile(r"子平[遗遺贵贵]?[书書调調]{0,2}|[遗遺][调調]?[书書]|贵[书書]")


def norm(s):
    """比对用：去标点、去版心标题碎片。"""
    return TITLE.sub("", PUNC.sub("", s))


def cmd_split(a):
    rows, nb = [], 0
    cur = None
    for ln in open(a.fmt, encoding="utf-8"):
        m = HDR.match(ln.strip())
        if m:
            cur = int(m.group(1))
            continue
        if cur is None:
            continue
        s = ln.strip()
        if not s or s.startswith("〔"):
            continue
        if BAZI.match(s):
            nb += 1
            continue
        t = PUNC.sub("", s)
        if not t:
            continue
        rows.append({"id": "%s%04d" % (a.id_prefix, len(rows) + 1), "page": cur,
                     "kind": "yun" if YUN.match(s) else "body", "text": t})
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("段 %d｜字 %d｜四柱行跳过 %d｜body %d｜yun %d → %s" % (
        len(rows), sum(len(r["text"]) for r in rows), nb,
        sum(1 for r in rows if r["kind"] == "body"),
        sum(1 for r in rows if r["kind"] == "yun"), a.out))
    return 0


def cmd_backfill(a):
    rows = [json.loads(l) for l in open(a.punc, encoding="utf-8")]
    it = iter(rows)
    cur, out, n = None, [], 0
    for ln in open(a.fmt, encoding="utf-8"):
        s = ln.strip()
        m = HDR.match(s)
        if m:
            cur = int(m.group(1))
            out.append(ln)
            continue
        if not s or s.startswith("〔") or BAZI.match(s):
            out.append(ln)
            continue
        r = next(it, None)
        if r is None:
            sys.stderr.write("段落数多于标点层：停在 %r\n" % s[:30])
            return 1
        if cur is not None and str(r.get("page")) != str(cur):
            sys.stderr.write("页号不符：读本第%d页 vs 标点层 %s（%s）\n" % (cur, r.get("page"), r.get("id")))
            return 1
        if norm(s) != norm(r.get("punct", "")):
            sys.stderr.write("原文不符 %s：%r vs %r\n" % (r.get("id"), s[:30], str(r.get("punct", ""))[:30]))
            return 1
        out.append(r["punct"] + "\n")
        n += 1
    left = next(it, None)
    if left is not None:
        sys.stderr.write("标点层段落多于读本：多出 %s\n" % left.get("id"))
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(out)
    print("回填段落 %d / %d → %s" % (n, len(rows), a.out))
    return 0


def main():
    ap = argparse.ArgumentParser(description="排版读本 ↔ 断句标点层：拆段与回填")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("split", help="排版读本 → segments.jsonl")
    sp.add_argument("--fmt", required=True, help="排版读本 txt（gjocr_fmt.py 产出）")
    sp.add_argument("--out", required=True, help="输出 segments.jsonl")
    sp.add_argument("--id-prefix", default="S", help="段 id 前缀，默认 S（S0001 起）")
    sp.set_defaults(fn=cmd_split)
    bp = sub.add_parser("backfill", help="标点层 jsonl → 标点读本 txt")
    bp.add_argument("--fmt", required=True, help="排版读本 txt")
    bp.add_argument("--punc", required=True, help="标点层 jsonl（gjocr_punc / refine / gapfill 的产出）")
    bp.add_argument("--out", required=True, help="输出 标点读本 txt")
    bp.set_defaults(fn=cmd_backfill)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
