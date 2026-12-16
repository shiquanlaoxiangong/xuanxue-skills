#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""断句标点层：给已分好段的文本加标点，并过「字符对齐闸」。

输入（二选一）
    --segments seg.jsonl   每行 {"id","text"}（text 为去掉标点的纯文本）
    --model <hf模型>        本地序列标注模型（如 ethanyt/guwen-punc）直接标点
    --from-file ann.jsonl  每行 {"id","punct"}，模型/大模型/人工给的带标点文本，
                           由本脚本对齐成「位点表」再统一过闸（不采信它的改字）

输出
    <out>.punc.jsonl  每段：text、puncts=[{at,mark,prob?}]、punct（渲染文本）、flags
    --render <txt>    可读文本（可选）

闸与体检（任何一条触发只标记，改字直接判失败）
    1 字符对齐闸：去掉标点与空白后，输出必须与 text 逐字相同；不等即失败，退出码 1。
    2 标点集合：只收 ，。、；：？！,.;:?! 八类。
    3 体检标记：术语内断点、干支对中间断开、一字成句、超长无标点段。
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

MARKS = set("，。、；：？！,.;:?!")
NORM = {",": "，", ".": "。", "?": "？", "!": "！", "\\": "、", ":": "：", ";": "；",
        "、": "、", "；": "；", "：": "：", "？": "？", "！": "！"}
CH2MARK = {",": "，", ".": "。", "?": "？", "!": "！", "\\": "、", ":": "：", ";": "；",
           "，": "，", "。": "。", "？": "？", "！": "！", "、": "、", "：": "：", "；": "；"}

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
SEQ = {GAN[i % 10] + ZHI[i % 12] for i in range(60)}


def strip_marks(s: str) -> str:
    return "".join(ch for ch in s if ch not in MARKS and not ch.isspace())


def load_terms():
    p = os.path.join(HERE, "terms.json")
    if not os.path.exists(p):
        return []
    d = json.load(open(p, encoding="utf-8")).get("terms", {})
    out = set(k for k in d if len(k) >= 2)
    for k, v in d.items():
        for f in ("alias", "simple"):
            x = v.get(f)
            if isinstance(x, str) and len(x) >= 2:
                out.add(x)
            elif isinstance(x, list):
                for y in x:
                    if isinstance(y, str) and len(y) >= 2:
                        out.add(y)
    return sorted(out, key=len, reverse=True)


def align(punct: str, text: str):
    """把带标点文本对齐成位点表 [(at, mark)]。at=字序号（在该字之后插入）。

    动态规划逐字对齐，不贪心：
    - 普通字符必须与原文当前字相同才前进；
    - 标点字符优先当原文（OCR 噪声里夹带的 ASCII 标点，如「!」「?」），
      与原文对不上才记为插入标点；
    - 两边同时走完才算通过。失败返回 (None, 原因)。"""
    import functools
    n = len(text)
    m = len(punct)
    marks = MARKS

    @functools.lru_cache(maxsize=None)
    def go(i, j):
        while i < m and punct[i].isspace():
            i += 1
        if i >= m:
            return () if j == n else None
        ch = punct[i]
        if j < n and ch == text[j]:
            r = go(i + 1, j + 1)
            if r is not None:
                return r
        if ch in marks:
            r = go(i + 1, j)
            if r is not None:
                return ((j, ch),) + r
        return None

    res = go(0, 0)
    if res is not None:
        return list(res), ""

    # 失败定位：按贪心口径报第一个对不上的位置
    at = 0
    for ch in punct:
        if ch.isspace():
            continue
        if ch in marks:
            continue
        if at >= n or ch != text[at]:
            return None, "位置%d（原文%d字）期望「%s」得到「%s」" % (
                at, n, text[at] if at < n else "<末尾>", ch)
        at += 1
    return None, "只对齐到 %d/%d 字（后文缺失）" % (at, n)


def diagnostics(text: str, puncts, terms):
    flags = []
    n = len(text)
    # 术语内断点：标点落在某个术语出现区间内部
    if terms:
        cut = {at for at, _ in puncts}
        for t in terms:
            L = len(t)
            start = 0
            while True:
                i = text.find(t, start)
                if i < 0:
                    break
                for p in range(i + 1, i + L):
                    if p in cut:
                        flags.append("术语内断点:%s@%d" % (t, p))
                start = i + 1
    # 干支对中间断开
    cut = {at for at, _ in puncts}
    for p in cut:
        if 0 < p < n and text[p - 1] + text[p] in SEQ:
            flags.append("干支对间断:%s@%d" % (text[p - 1] + text[p], p))
    # 一字成句：两个标点之间只有 1 个字
    prev = 0
    lastmark_i = None
    for at, m in puncts:
        if at - prev == 1 and prev > 0:
            flags.append("一字句:%s@%d" % (text[prev - 1], at))
        prev = at
    # 断点分布
    pos = [0] + [a for a, _ in puncts] + [n]
    gaps = [pos[i + 1] - pos[i] for i in range(len(pos) - 1)]
    maxgap = max(gaps) if gaps else n
    if maxgap > 40:
        flags.append("超长无标点:%d字" % maxgap)
    return flags, {"n_char": n, "n_mark": len(puncts),
                   "density_per100": round(len(puncts) * 100.0 / max(1, n), 1),
                   "max_gap": maxgap}


# ---------------------------------------------------------------- 本地模型后端

def model_punctuate(segments, model_id, threshold=0.55, window=460, overlap=60):
    import torch
    from transformers import AutoModelForTokenClassification, AutoTokenizer

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForTokenClassification.from_pretrained(model_id).to(dev).eval()
    id2label = model.config.id2label
    print("[模型] %s → %s，标签 %s" % (model_id, dev, list(id2label.values())))

    out = []
    for seg in segments:
        text = seg["text"]
        n = len(text)
        # 逐字累计各类 logits（重叠窗取平均）
        acc, cnt = None, None
        s, step = 0, window - overlap
        while s < n:
            e = min(n, s + window)
            sub = text[s:e]
            enc = tok(sub, return_tensors="pt", truncation=True, max_length=512,
                      return_offsets_mapping=True)
            offs = enc.pop("offset_mapping")[0].tolist()
            enc = {k: v.to(dev) for k, v in enc.items()}
            with torch.no_grad():
                logits = model(**enc).logits[0].float().cpu()
            probs = torch.softmax(logits, dim=-1)
            if acc is None:
                acc = [[0.0] * probs.shape[1] for _ in range(n)]
                cnt = [0] * n
            for ti, (a, b) in enumerate(offs):
                if b - a <= 0:
                    continue                    # 特殊符号
                ci = s + b - 1                  # 多字 token 归到末字
                if 0 <= ci < n:
                    row = probs[ti]
                    for li in range(len(row)):
                        acc[ci][li] += float(row[li])
                    cnt[ci] += 1
            if e >= n:
                break
            s += step
        puncts = []
        for i in range(n):
            if not cnt[i]:
                continue
            row = [x / cnt[i] for x in acc[i]]
            li = max(range(len(row)), key=lambda k: row[k])
            lab = id2label[str(li)] if str(li) in id2label else id2label.get(li, "O")
            if lab == "O":
                continue
            p = row[li]
            if p < threshold:
                continue
            ch = lab.split("-", 1)[-1] if "-" in lab else lab
            m = CH2MARK.get(ch)
            if not m:
                continue
            puncts.append({"at": i + 1, "mark": m, "prob": round(p, 3)})
        out.append((seg, puncts))
    return out


# ---------------------------------------------------------------- 入口

def render_text(text: str, puncts) -> str:
    by = {}
    for at, m in puncts:
        by.setdefault(at, []).append(m)
    buf = []
    for i in range(len(text) + 1):
        buf.append("".join(by.get(i, [])))
        if i < len(text):
            buf.append(text[i])
    return "".join(buf)


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="gjocr_punc", description="断句标点层 + 字符对齐闸")
    ap.add_argument("--segments", required=True, help="分段 jsonl，每行 {id,text}")
    ap.add_argument("--model", help="本地序列标注模型 id（transformers）；与 --from-file 二选一")
    ap.add_argument("--model-dir", help="模型本地目录（离线时用），默认取 --model")
    ap.add_argument("--from-file", help="已带标点的 jsonl，每行 {id,punct}")
    ap.add_argument("--threshold", type=float, default=0.55, help="模型标点概率下限")
    ap.add_argument("--out", help="输出 .punc.jsonl；默认 <segments目录>/punc.jsonl")
    ap.add_argument("--render", help="渲染成可读 txt")
    a = ap.parse_args(argv)

    segs = [json.loads(l) for l in open(a.segments, encoding="utf-8") if l.strip()]
    by_id = {s["id"]: s for s in segs}
    terms = load_terms()
    results = []
    fail = 0

    if a.model or a.model_dir:
        raw = model_punctuate(segs, a.model_dir or a.model, threshold=a.threshold)
        pairs = [(seg, [(x["at"], x["mark"], x.get("prob")) for x in pts]) for seg, pts in raw]
    elif a.from_file:
        ann = {r["id"]: r["punct"] for r in
               (json.loads(l) for l in open(a.from_file, encoding="utf-8") if l.strip())}
        pairs = []
        for s in segs:
            if s["id"] not in ann:
                print("[失败] 缺段 %s" % s["id"])
                fail += 1
                continue
            al, err = align(ann[s["id"]], s["text"])
            if al is None:
                print("[闸失败] %s %s" % (s["id"], err))
                fail += 1
                results.append({"id": s["id"], "page": s.get("page"), "kind": s.get("kind"),
                                "text": s["text"], "ok": False, "error": err,
                                "puncts": [], "punct": "", "flags": ["改字或丢字"]})
                continue
            pairs.append((s, [(p, m, None) for p, m in al]))
    else:
        raise SystemExit("给 --model 或 --from-file 之一")

    for s, plist in pairs:
        plist = sorted(plist, key=lambda x: x[0])
        for p, m, _ in plist:
            if m not in MARKS:
                print("[闸失败] %s 非法标点 %r" % (s["id"], m))
                fail += 1
        puncts = [{"at": p, "mark": m, **({"prob": pr} if pr is not None else {})}
                  for p, m, pr in plist]
        flags, st = diagnostics(s["text"], [(p, m) for p, m, _ in plist], terms)
        rec = {"id": s["id"], "page": s.get("page"), "kind": s.get("kind"),
               "text": s["text"], "ok": True, "puncts": puncts,
               "punct": render_text(s["text"], [(p, m) for p, m, _ in plist]),
               "flags": flags, "stats": st}
        results.append(rec)
        print("%s %-5s 字%3d 标%2d 密度%4.1f 最长无标%2d %s" % (
            s["id"], s.get("kind", ""), st["n_char"], st["n_mark"],
            st["density_per100"], st["max_gap"],
            ("  ⚠ " + "；".join(flags[:3])) if flags else ""))

    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.segments)), "punc.jsonl")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if a.render:
        with open(a.render, "w", encoding="utf-8", newline="\n") as f:
            for r in results:
                f.write("【%s｜第%s页｜%s】\n%s\n\n" % (
                    r["id"], r.get("page", "?"), r.get("kind", "?"), r.get("punct") or r.get("error", "")))
    ok = [r for r in results if r.get("ok")]
    print("\n段 %d｜通过 %d｜闸失败 %d｜有体检标记 %d｜标点 %d 个｜总字 %d｜输出 %s" % (
        len(results), len(ok), fail, sum(1 for r in ok if r["flags"]),
        sum(x["stats"]["n_mark"] for x in ok), sum(x["stats"]["n_char"] for x in ok), out))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
