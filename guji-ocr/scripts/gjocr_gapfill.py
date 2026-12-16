#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""标点层三轮：补长缺口。

两步：
  1 dump：从标点层 jsonl（refined.jsonl）找出 len>=TH 的「无标点缺口」，导出任务
        tasks.jsonl  每行 {key,seg,at,len,frag}
        tasks_view.txt  每行 "key seg len 上下文〔缺口原文〕上下文"（带标点渲染）
  2 merge：把补标表（TSV：key<TAB>带标点缺口文本）合并回去。去标点后必须与 frag
        逐字相同；新标点只能落在缺口内部，不能与已有标点重合；合并后重算体检。

用法：
  python gjocr_gapfill.py dump  --in refined.jsonl --th 15 --out tasks.jsonl --view tasks_view.txt
  python gjocr_gapfill.py merge --in refined.jsonl --tasks tasks.jsonl --ann ann.tsv --out refined3.jsonl
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from gjocr_punc import diagnostics, load_terms, render_text  # noqa: E402

MARKS = set("，。、；：？！,.;:?!")


def _render(s, by, x, y):
    out = []
    for k in range(x, y + 1):
        out.append("".join(by.get(k, [])))
        if k < len(s):
            out.append(s[k])
    return "".join(out)


def cmd_dump(a):
    rows = [json.loads(l) for l in open(a.inp, encoding="utf-8") if l.strip()]
    tasks, lines = [], []
    for r in rows:
        s = r["text"]
        by = {}
        for p in r["puncts"]:
            by.setdefault(p["at"], []).append(p["mark"])
        pos = [0] + [p["at"] for p in r["puncts"]] + [len(s)]
        for i in range(len(pos) - 1):
            x, y = pos[i], pos[i + 1]
            if y - x < a.th:
                continue
            key = "G%03d" % (len(tasks) + 1)
            frag = s[x:y]
            tasks.append({"key": key, "seg": r["id"], "at": x, "len": y - x, "frag": frag})
            left = _render(s, by, max(0, x - a.ctx), x - 1) if x > 0 else "∅"
            right = _render(s, by, y, min(len(s) - 1, y + a.ctx)) if y < len(s) else "∅"
            lines.append("%s %s %d  %s〔%s〕%s" % (key, r["id"], y - x, left, frag, right))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    with open(a.view, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print("缺口>=%d：%d 处，%d 段，%d 字 → %s" % (
        a.th, len(tasks), len({t["seg"] for t in tasks}), sum(t["len"] for t in tasks), a.out))


def cmd_merge(a):
    tasks = {t["key"]: t for t in (json.loads(l) for l in open(a.tasks, encoding="utf-8") if l.strip())}
    rows = [json.loads(l) for l in open(a.inp, encoding="utf-8") if l.strip()]
    byid = {r["id"]: r for r in rows}
    terms = load_terms()
    added, bad = 0, []
    for ln in open(a.ann, encoding="utf-8-sig"):
        ln = ln.rstrip("\n")
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        if "\t" not in ln:
            bad.append("缺 TAB：%r" % ln[:40])
            continue
        key, punc = ln.split("\t", 1)
        t = tasks[key]
        rec = byid[t["seg"]]
        plain = "".join(c for c in punc if c not in MARKS and not c.isspace())
        if plain != t["frag"]:
            bad.append("%s 文字不符：%r vs %r" % (key, plain, t["frag"]))
            continue
        pts = {p["at"]: p for p in rec["puncts"]}
        idx, ins, clash = 0, [], []
        for c in punc:
            if c in MARKS:
                at = t["at"] + idx
                if at in pts or at in ins or idx <= 0 or idx >= len(t["frag"]):
                    clash.append((at, c))
                else:
                    ins.append(at)
            elif not c.isspace():
                idx += 1
        if clash:
            bad.append("%s 位点冲突：%s" % (key, clash[:4]))
            continue
        for at in ins:
            pts[at] = {"at": at, "mark": None}
        idx = 0
        for c in punc:
            if c in MARKS:
                pts[t["at"] + idx]["mark"] = c
                pts[t["at"] + idx].update({"src": a.src, "key": key})
            elif not c.isspace():
                idx += 1
        rec["puncts"] = [pts[k] for k in sorted(pts)]
        added += len(ins)
    if bad:
        print("失败 %d 条（未写输出）：" % len(bad))
        for b in bad:
            print("  ", b)
        return 1
    for r in rows:
        flags, st = diagnostics(r["text"], [(p["at"], p["mark"]) for p in r["puncts"]], terms)
        r["flags"], r["stats"] = flags, st
        r["punct"] = render_text(r["text"], [(p["at"], p["mark"]) for p in r["puncts"]])
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    nseg = sum(1 for r in rows if any(p.get("src") == a.src for p in r["puncts"]))
    fc = collections.Counter(x.split(":")[0] for r in rows for x in r["flags"])
    print("补标 %d 个，涉及 %d 段；总标点 %d；flags %s → %s" % (
        added, nseg, sum(len(r["puncts"]) for r in rows), dict(fc), a.out))
    return 0


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="gjocr_gapfill", description="长缺口补标（三轮）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump")
    d.add_argument("--in", dest="inp", required=True)
    d.add_argument("--th", type=int, default=15)
    d.add_argument("--ctx", type=int, default=8)
    d.add_argument("--out", required=True)
    d.add_argument("--view", required=True)
    d.set_defaults(func=cmd_dump)
    m = sub.add_parser("merge")
    m.add_argument("--in", dest="inp", required=True)
    m.add_argument("--tasks", required=True)
    m.add_argument("--ann", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--src", default="llm-gapfill")
    m.set_defaults(func=cmd_merge)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
