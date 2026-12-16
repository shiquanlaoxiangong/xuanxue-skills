#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""标点层的二轮打磨：规则补标 + 人工修标表 + 版心标题碎片清理。

在 gjocr_punc.py 的位点表（punc jsonl）之上工作，不改原文用字（清理层除外，
清理只删去版心标题碎片并同步重映射位点）。

做三件事（各自可关）：
  1 --edits edits.json  修标表：{"S1234":[{"op":"del","at":12},{"op":"add","at":14,"mark":"，"}]}
  2 --clean-titles      删掉夹在正文里的版心标题碎片（版心书名残片，如 F 书书名），
                        并删除落在碎片内部及紧贴其末尾的标点、整体左移位点
  3 --no-rules          关闭套语规则补标（默认开）：四柱后的“运行初干支”、
                        “干支运中/末/半”、“相配柱…”、“其为人也”、“上人庇下” 后
                        若 1 字范围内没有标点，补一个逗号

所有步骤完成后用 gjocr_punc.diagnostics 重算体检标记与 stats，并打印前后对比。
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

from gjocr_punc import diagnostics, load_terms, render_text  # noqa: E402

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
# OCR 容错只放在该放的字上：干位容 已/巳/戊/戍，支位容 已/巳（OCR 常把己、巳认成已）
GAN_X = "[" + GAN + "已巳戊戍]"
ZHI_X = "[" + ZHI + "已巳]"
DZ = GAN_X + ZHI_X

RULES = [
    ("yun_start", re.compile(r"%s[运運連连][中末半]" % DZ), "，"),
    ("yun_chu", re.compile(r"[运運連连][行][初]" + GAN_X + ZHI_X), "，"),
    ("xiangpei", re.compile(r"相[配记](?=柱)"), "，"),
    ("qiren", re.compile(r"其[为為][人][也也]"), "，"),
    ("shangren", re.compile(r"上人庇下"), "，"),
]

TITLE_RX = re.compile(r"子平[遗遺贵贵]?[书書调調]{0,2}|[遗遺][调調]?[书書]|贵[书書]")


def apply_edits(rec, ops, bad):
    pts = {p["at"]: p["mark"] for p in rec["puncts"]}
    for op in ops:
        at = op["at"]
        if op["op"] == "del":
            if at not in pts:
                print("[修标失败] %s 位置 %d 无标点可删" % (rec["id"], at))
                bad.append(rec["id"])
            else:
                del pts[at]
        elif op["op"] == "add":
            if at in pts:
                if pts[at] != op["mark"]:
                    print("[修标失败] %s 位置 %d 已有标点 %s，要加 %s" % (
                        rec["id"], at, pts[at], op["mark"]))
                    bad.append(rec["id"])
            else:
                pts[at] = op["mark"]
        elif op["op"] == "set":
            pts[at] = op["mark"]
        else:
            raise SystemExit("未知修标操作 %r" % op)
    rec["puncts"] = [{"at": a, "mark": m} for a, m in sorted(pts.items())]
    return rec


def clean_titles(rec, bad):
    text = rec["text"]
    spans = [(m.start(), m.end(), m.group()) for m in TITLE_RX.finditer(text)]
    if not spans:
        return rec, []
    spans.sort()
    dropped, kept = [], []
    for p in rec["puncts"]:
        hit = None
        for s, e, g in spans:
            if s < p["at"] <= e:
                hit = (s, e, g)
                break
        if hit:
            dropped.append((p["at"], p["mark"], hit[2]))
        else:
            kept.append(p)
    # 左移位点
    new_pts = []
    for p in kept:
        a = p["at"]
        for s, e, _ in spans:
            if a > e:
                a -= (e - s)
            elif a > s:
                a = s            # 不应发生（上面的 drop 已处理）
        new_pts.append((a, p["mark"]))
    # 去重：同位置保留更强的标点
    rank = {"。": 4, "？": 3, "！": 3, "；": 2, "：": 2, "，": 1, "、": 1}
    by = {}
    for a, m in new_pts:
        if a not in by or rank.get(m, 0) > rank.get(by[a], 0):
            by[a] = m
    nt = []
    pos = 0
    for s, e, _ in spans:
        nt.append(text[pos:s])
        pos = e
    nt.append(text[pos:])
    rec["text"] = "".join(nt)
    rec["puncts"] = [{"at": a, "mark": m} for a, m in sorted(by.items())]
    return rec, dropped


def fix_misplaced(rec):
    """套语处的错位标点：不是漏断，是断在了前一个字上。

    1) 干支运，中/末/半  → 把逗号从“运”后移到“中/末/半”后
    2) 运行初，干支，…   → 删掉“初”后的逗号（“运行初庚辰，…”）
    """
    s = rec["text"]
    pts = {p["at"]: p["mark"] for p in rec["puncts"]}
    fixes = []
    rz = re.compile("^%s%s$" % (GAN_X, ZHI_X))
    rz_yun = re.compile("^%s%s$" % (GAN_X, ZHI_X[:-1] + "成]"))   # 戌 常被认成 成
    for i, ch in enumerate(s):
        if ch in "运運連连" and i >= 2 and i + 1 < len(s) and s[i + 1] in "中末半" \
                and rz_yun.match(s[i - 2:i]) and pts.get(i + 1) == "，":
            del pts[i + 1]
            pts.setdefault(i + 2, "，")
            fixes.append(("yun", s[i - 2:i + 2]))
    for m in re.finditer("运行初", s):
        k = m.start() + 3                      # 该位置 = “初”后；其后两个字应为干支
        if k + 2 <= len(s) and pts.get(k) == "，" and rz.match(s[k:k + 2]) \
                and (k + 2) in pts:
            del pts[k]
            fixes.append(("yun_chu", s[m.start():k + 2]))
    rec["puncts"] = [{"at": k, "mark": v} for k, v in sorted(pts.items())]
    return rec, fixes


def apply_rules(rec):
    text = rec["text"]
    have = {p["at"] for p in rec["puncts"]}
    adds = []
    for name, rx, mark in RULES:
        for m in rx.finditer(text):
            e = m.end()
            if e >= len(text):
                continue
            if any(x in have for x in (e - 1, e, e + 1)):
                continue
            have.add(e)
            adds.append({"at": e, "mark": mark, "src": "rule", "rule": name})
    rec["puncts"] = sorted(rec["puncts"] + adds, key=lambda p: p["at"])
    return rec, adds


def counts(rec, terms):
    flags, st = diagnostics(rec["text"], [(p["at"], p["mark"]) for p in rec["puncts"]], terms)
    return flags, st


def flag_kind(f):
    return f.split(":", 1)[0]


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="gjocr_refine", description="标点层二轮打磨")
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--edits")
    ap.add_argument("--out", required=True)
    ap.add_argument("--render")
    ap.add_argument("--clean-titles", action="store_true")
    ap.add_argument("--no-rules", action="store_true")
    a = ap.parse_args(argv)

    rows = [json.loads(l) for l in open(a.inp, encoding="utf-8") if l.strip()]
    edits = json.load(open(a.edits, encoding="utf-8")) if a.edits else {}
    terms = load_terms()
    bad = []
    n_rule = 0
    n_drop = 0
    n_fix = 0
    fix_kinds = {}
    before = {"flags": {}, "segs": 0}
    after = {"flags": {}, "segs": 0}

    for r in rows:
        f0, _ = counts(r, terms)
        before["flags"]["有flag"] = before["flags"].get("有flag", 0) + bool(f0)
        for f in f0:
            k = flag_kind(f)
            before["flags"][k] = before["flags"].get(k, 0) + 1
        r["puncts"] = sorted(r["puncts"], key=lambda p: p["at"])
        if r["id"] in edits:
            r = apply_edits(r, edits[r["id"]], bad)
        if a.clean_titles:
            r, dr = clean_titles(r, bad)
            n_drop += len(dr)
        r, fx = fix_misplaced(r)
        n_fix += len(fx)
        for k, _ in fx:
            fix_kinds[k] = fix_kinds.get(k, 0) + 1
        if not a.no_rules:
            r, ad = apply_rules(r)
            n_rule += len(ad)
        f1, st = counts(r, terms)
        for f in f1:
            k = flag_kind(f)
            after["flags"][k] = after["flags"].get(k, 0) + 1
        after["flags"]["有flag"] = after["flags"].get("有flag", 0) + bool(f1)
        r["flags"] = f1
        r["stats"] = st
        r["punct"] = render_text(r["text"], [(p["at"], p["mark"]) for p in r["puncts"]])
        r["ok"] = True

    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if a.render:
        with open(a.render, "w", encoding="utf-8", newline="\n") as f:
            for r in rows:
                f.write("【%s｜第%s页｜%s】\n%s\n\n" % (
                    r["id"], r.get("page", "?"), r.get("kind", "?"), r["punct"]))
    print("段 %d｜修标表命中 %d 段｜标题碎片清理 %d 处｜错位修正 %d 处 %s｜规则补标 %d 个｜修标冲突 %d" % (
        len(rows), sum(1 for r in rows if r["id"] in edits), n_drop, n_fix,
        json.dumps(fix_kinds, ensure_ascii=False), n_rule, len(bad)))
    print("体检前:", json.dumps(before["flags"], ensure_ascii=False))
    print("体检后:", json.dumps(after["flags"], ensure_ascii=False))
    print("标点总数: %d → %d" % (
        sum(len(r["puncts"]) for r in rows) - n_rule, sum(len(r["puncts"]) for r in rows)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
