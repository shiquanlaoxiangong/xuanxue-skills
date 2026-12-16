# -*- coding: utf-8 -*-
"""命令行入口。

用法
    python scripts/gjocr_run.py --list                      列出可处理的文件与进度
    python scripts/gjocr_run.py --book "<路径或相对名>"       跑整本
    python scripts/gjocr_run.py --book "..." --pages 1-20   只跑前 20 页
    python scripts/gjocr_run.py --all                      跑全部未完成的
    python scripts/gjocr_run.py --book "..." --force       重跑已完成的
    python scripts/gjocr_run.py --img "照片目录"            跑照片（jpg/png/tif）

产出（写在源文件旁的 text/ 下）
    <stem>.txt           每页 [[pN]] 开头，一列一行，行尾标可疑字序
    <stem>.jsonl         每页一行 JSON：列坐标、文本、可疑字位置
    <stem>.suspect.tsv   待核清单：页/列/字序/字/上下文
    <stem>.report.json   统计：页数、均分、可疑字占比、耗时
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from gjocr_paths import lib_root

HEADER = """# 古籍 OCR 结果（gjocr：版面几何切列 + 字格切字 + 整行识别）
# **机器识别，未经校对。** 引文必须回原件核。
# 行首 [[pN]] 为 PDF 页码（从 1 起），不是书内页码。
# 行首 |NOTE| 为双行夹注（小字注文），与正文分开标出。
# 版心、书耳、藏书印不进本文件，另存 <stem>.margin.txt：它们认不准，
#     混进来会污染正文、字频与术语统计。
# 行尾 |c0.80| 该列平均置信度；|s1,5| 第 1、5 个字两尺度识别不一致，优先核这几个；
#      |whole| 整段不可信，须重做。
# 标注一律纯 ASCII：下游删非汉字时会被整段去掉，不会掺进正文。
# 引擎：PP-OCRv6-small（本机 onnxruntime）
"""


# ---------------------------------------------------------------- 路径

def _root_hint(path: str, root: str | None = None) -> str:
    """相对名解析：支持只给书名片段，自动在书库里找。"""
    if os.path.isabs(path) and os.path.exists(path):
        return path
    bases = [os.getcwd()]
    lib = lib_root(root)
    if lib not in bases:
        bases.append(lib)
    for base in bases:
        cand = os.path.join(base, path)
        if os.path.exists(cand):
            return cand
    # 模糊匹配文件名
    for base in bases:
        for dp, _, fn in os.walk(base):
            for f in fn:
                if path in f and f.lower().endswith((".pdf", ".jpg", ".png", ".tif", ".tiff")):
                    return os.path.join(dp, f)
    raise SystemExit("找不到文件：%s（已查 %s；用 --root 指定书库）"
                     % (path, "、".join(bases)))


def out_paths(src: str) -> dict:
    d = os.path.join(os.path.dirname(src), "text")
    os.makedirs(d, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]
    return {
        "dir": d,
        "stem": stem,
        "txt": os.path.join(d, stem + ".txt"),
        "jsonl": os.path.join(d, stem + ".jsonl"),
        "suspect": os.path.join(d, stem + ".suspect.tsv"),
        "report": os.path.join(d, stem + ".report.json"),
        "margin": os.path.join(d, stem + ".margin.txt"),
        "parts": os.path.join(d, ".parts", stem),
    }


# ---------------------------------------------------------------- 单页 / 分块

_REC = {}


def _rec(model: str, verify: str | None):
    key = (model, verify)
    if key not in _REC:
        from gjocr_engine import Recognizer
        _REC[key] = Recognizer(primary=model, verify=verify)
    return _REC[key]


def _run_chunk(job):
    """worker：跑一段连续页码，返回该段的页记录列表。

    每跑完一页就追加写自己的 part 文件（各 worker 文件互不相同，不存在
    并发写冲突）。中断后重跑只补缺页——整本几百页的书跑到一半崩掉，
    不至于从头再来。
    """
    src, pages, opt, idx, pdir = job
    import numpy as np  # noqa: F401
    from gjocr_imageops import iter_pages
    from gjocr_pipeline import process_page

    done = {}
    part = os.path.join(pdir, "%03d.jsonl" % idx) if pdir else None
    if part and os.path.exists(part):
        for ln in open(part, encoding="utf-8"):
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
                done[int(r["page"])] = r
            except Exception:
                continue

    rec = _rec(opt["model"], opt["verify"])
    fh = open(part, "a", encoding="utf-8", newline="\n") if part else None
    out = []
    try:
        for pno, img in iter_pages(src, zoom=opt.get("zoom"), only=set(pages)):
            if pno in done:
                out.append(done[pno])
                continue
            r = process_page(img, rec, page_no=pno,
                             do_deskew=opt.get("deskew", False),
                             min_score=opt.get("min_score", 0.86),
                             use_dual=opt.get("use_dual", False),
                             fix_skew=not opt.get("no_fix_skew", False),
                             glyph_gray=opt.get("gray_glyph", False),
                             force_dir=opt.get("force_dir"),
                             two_page=opt.get("two_page", True))
            out.append(r)
            if fh:
                fh.write(json.dumps(r, ensure_ascii=False, default=_jd) + "\n")
                fh.flush()
    finally:
        if fh:
            fh.close()
    return out


def _split_jobs(src: str, pages: list[int], jobs: int, opt: dict, pdir: str | None = None):
    if jobs <= 1 or len(pages) <= 2:
        return [(src, pages, opt, 0, pdir)]
    size = max(1, len(pages) // jobs + 1)
    return [(src, pages[i:i + size], opt, i // size, pdir)
            for i in range(0, len(pages), size)]


# ---------------------------------------------------------------- 落盘

def _jd(o):
    """numpy 标量转原生类型，保证 JSON 可序列化。"""
    try:
        return int(o)
    except Exception:
        try:
            return float(o)
        except Exception:
            return str(o)


def _write_outputs(src: str, results: list[dict], seconds: float, opt: dict) -> dict:
    from gjocr_pipeline import page_text

    p = out_paths(src)
    results = sorted(results, key=lambda r: r["page"])
    lines = [HEADER]
    susp_rows = ["# 页\t列\t字序\t列内上下文（前6/后6）\t列分\t整列文本"]
    margin_rows = ["# 版心／书耳／藏书印：认不准，且不属于正文。单独存放，不混入正文流。",
                   "# 页\t列\t列分\t文本"]
    all_scores, n_char, n_susp, n_bad = [], 0, 0, 0

    for r in results:
        lines.append("[[p%d]]  %dx%d  %s  %d列%s" % (
            r["page"], r["size"][0], r["size"][1], r["direction"], r["n_col"],
            "  纠偏%+.2f°" % r["skew"]["angle"] if r.get("skew", {}).get("rotated") else ""))
        lines.append(page_text(r, mark=True, include_margin=False))
        lines.append("")
        if r.get("degraded"):
            n_bad += 1
        for ci, c in enumerate(r["cols"]):
            if c.get("kind") == "margin":
                # 版心/书耳列不进正文，也不进均分：它们本来就认不准
                # （0.2–0.5 分），混进 all_scores 会把整本书的均分拉到
                # 0.6x，看着像识别失败，其实是干净的正文本。
                margin_rows.append("%d\t%d\t%.2f\t%s" % (
                    r["page"], ci + 1, c["score"], c["text"]))
                continue
            all_scores.append(c["score"])
            n_char += len(c["text"])
            for s in c.get("suspects", []):
                n_susp += 1
                pos = s["pos"]
                ctx = c["text"][max(0, pos - 6):pos + 7]
                mark = c["text"][pos:pos + 1] or "?"
                susp_rows.append("%d\t%d\t%d\t…%s【%s】%s…\t%.2f\t%s" % (
                    r["page"], ci + 1, pos + 1,
                    c["text"][max(0, pos - 6):pos], mark,
                    c["text"][pos + 1:pos + 7], c["score"], c["text"]))

    with open(p["txt"], "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    with open(p["margin"], "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(margin_rows))
    with open(p["jsonl"], "w", encoding="utf-8", newline="\n") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False, default=_jd) + "\n")
    with open(p["suspect"], "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(susp_rows))

    report = {
        "stem": p["stem"], "src": src,
        "pages_done": len(results),
        "page_range": [results[0]["page"], results[-1]["page"]] if results else [],
        "engine": "PP-OCRv6-small",
        "mean_score": round(sum(all_scores) / len(all_scores), 4) if all_scores else 0.0,
        "n_char": n_char,
        "n_degraded_pages": n_bad,
        "degraded_pages": [x["page"] for x in results if x.get("degraded")],
        "n_suspect": n_susp,
        "suspect_ratio": round(n_susp / n_char, 4) if n_char else 0.0,
        "skew_fixed": [{"page": r["page"], "angle": r["skew"]["angle"]}
                       for r in results if r.get("skew", {}).get("rotated")],
        "glyph_source": "gray" if opt.get("gray_glyph") else "binary",
        "seconds": round(seconds, 1),
        "sec_per_page": round(seconds / max(1, len(results)), 2),
        "options": {k: v for k, v in opt.items() if k != "quiet"},
        "finished": time.strftime("%Y-%m-%d %H:%M:%S"),
        "note": "机器识别，未经校对；疑字序即两次尺度不一致处，优先核",
    }
    with open(p["report"], "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=1, default=_jd)
    return report


# ---------------------------------------------------------------- 主流程

def _opt_sig(opt: dict) -> str:
    """选项指纹：缓存按参数分目录，改参数不会把旧页混进新结果。

    这是踩过的坑的近亲——缓存复用最怕「参数变了但缓存没失效」，
    出来的是一半旧参数、一半新参数的书，而且看不出哪里不对。
    """
    import hashlib
    keys = ("model", "verify", "use_dual", "gray_glyph", "no_fix_skew",
            "deskew", "min_score", "zoom", "cross", "force_dir", "two_page")
    s = "|".join("%s=%r" % (k, opt.get(k)) for k in keys)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def run_file(src: str, opt: dict) -> dict:
    from gjocr_imageops import page_count
    total = page_count(src)
    if opt.get("pages"):
        s, e = opt["pages"]
        pages = list(range(max(1, s), min(total, e) + 1))
    else:
        pages = list(range(1, total + 1))

    t0 = time.time()
    p = out_paths(src)
    pdir = os.path.join(p["parts"], _opt_sig(opt))
    if opt.get("force"):
        shutil.rmtree(p["parts"], ignore_errors=True)
    os.makedirs(pdir, exist_ok=True)

    jobs = _split_jobs(src, pages, opt.get("jobs", 1), opt, pdir)
    results = []
    if len(jobs) == 1:
        results = _run_chunk(jobs[0])
    else:
        with ProcessPoolExecutor(max_workers=min(len(jobs), opt.get("jobs", 1))) as ex:
            for part in ex.map(_run_chunk, jobs):
                results.extend(part)

    uniq = {}
    for r in results:
        uniq[int(r["page"])] = r
    results = [uniq[k] for k in sorted(uniq)]
    rep = _write_outputs(src, results, time.time() - t0, opt)

    got = {int(r["page"]) for r in results}
    if not set(pages) - got:              # 请求的页全齐了，才清中间件
        shutil.rmtree(pdir, ignore_errors=True)
        if os.path.isdir(p["parts"]) and not os.listdir(p["parts"]):
            os.rmdir(p["parts"])
    else:
        rep["missing_pages"] = sorted(set(pages) - got)[:20]
    return rep


def list_targets(base=None):
    base = lib_root(base)
    rows = []
    for dp, _, fn in os.walk(base):
        if os.sep + "text" in dp or "_tools" in dp:
            continue
        for f in fn:
            if f.lower().endswith(".pdf"):
                p = os.path.join(dp, f)
                op = out_paths(p)
                st = "未做"
                if os.path.exists(op["report"]):
                    try:
                        r = json.load(open(op["report"], encoding="utf-8"))
                        if r.get("engine", "").startswith("PP-OCRv6") and "mean_score" in r:
                            st = "已做 %d页 均分%.3f 疑%.1f%%" % (
                                r.get("pages_done", 0), r["mean_score"],
                                r.get("suspect_ratio", 0) * 100)
                        else:
                            st = "旧版 %d页" % r.get("pages_done", 0)
                    except Exception:
                        st = "报告损坏"
                rows.append((os.path.relpath(p, base), os.path.getsize(p) / 1048576, st))
    rows.sort()
    print("%-58s %7s  %s" % ("文件", "MB", "状态"))
    print("-" * 92)
    for rel, sz, st in rows:
        print("%-58s %7.1f  %s" % (rel[:58], sz, st))
    print("\n共 %d 个 PDF" % len(rows))


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="gjocr", description="古籍竖排 OCR")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--book", help="PDF 路径或书名片段")
    ap.add_argument("--img", help="照片目录或单张图")
    ap.add_argument("--all", action="store_true", help="跑文献库里全部未完成的 PDF")
    ap.add_argument("--pages", help="页码区间，如 1-20")
    ap.add_argument("--model", default="v6s", choices=["v6s", "v6m", "v5s", "cht"])
    ap.add_argument("--verify", default=None, choices=[None, "v6s", "v6m", "v5s", "cht"],
                    help="复核模型（低分时启用），一般不用给")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-cross-check", action="store_true", help="关掉双尺度比对（快一倍，但不出疑字清单）")
    ap.add_argument("--no-dual", action="store_true", help="关闭双行夹注检测（默认开）")
    ap.add_argument("--deskew", action="store_true", help="手机照片做透视矫正")
    ap.add_argument("--no-fix-skew", action="store_true",
                    help="关闭页级微倾斜纠正（默认开；斜 1° 就会串列）")
    ap.add_argument("--gray-glyph", action="store_true",
                    help="用归一灰度图而非二值图取字形。实测差异很小，木刻断笔多时可试")
    ap.add_argument("--force-vertical", action="store_true",
                    help="强制竖排。排印本把命例排成横长方框时自动判必判成横排，"
                         "整页读成横向串字，这种版式必须强制")
    ap.add_argument("--no-two-page", action="store_true",
                    help="关掉中缝切分。已手工切成单框的页要关，否则框内列间空白"
                         "会被当成装订线，十来列劈成两半")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--root", default=None,
                    help="书库根目录。默认取环境变量 GJOCR_LIB，都没有则用当前目录")
    a = ap.parse_args(argv)

    if a.list or not (a.book or a.img or a.all):
        list_targets(a.root)
        return

    pages = None
    if a.pages:
        s, e = (a.pages.split("-", 1) + [a.pages])[:2] if "-" in a.pages else (a.pages, a.pages)
        pages = (int(s), int(e))

    opt = {
        "model": a.model, "verify": a.verify, "pages": pages,
        "jobs": a.jobs, "min_score": 0.86,
        "use_dual": not a.no_dual, "deskew": a.deskew,
        "no_fix_skew": a.no_fix_skew, "gray_glyph": a.gray_glyph,
        "force": a.force, "cross": not a.no_cross_check,
        "force_dir": "v" if a.force_vertical else None,
        "two_page": not a.no_two_page,
    }

    import gjocr_engine as _eng
    _eng.CROSS_CHECK = not a.no_cross_check

    targets = []
    if a.book:
        targets = [_root_hint(a.book, a.root)]
    elif a.img:
        p = _root_hint(a.img, a.root)
        if os.path.isdir(p):
            targets = sorted(sum([glob.glob(os.path.join(p, "*." + e)) for e in
                                  ("jpg", "jpeg", "png", "tif", "tiff", "bmp")], []))
        else:
            targets = [p]
    elif a.all:
        for dp, _, fn in os.walk(lib_root(a.root)):
            if os.sep + "text" in dp or "_tools" in dp:
                continue
            for f in fn:
                if f.lower().endswith(".pdf"):
                    targets.append(os.path.join(dp, f))
        targets.sort()
        if not a.force:
            keep = []
            for t in targets:
                rp = out_paths(t)["report"]
                if os.path.exists(rp):
                    try:
                        r = json.load(open(rp, encoding="utf-8"))
                        if r.get("engine", "").startswith("PP-OCRv6") and not pages:
                            continue
                    except Exception:
                        pass
                keep.append(t)
            targets = keep

    ok = fail = 0
    for t in targets:
        try:
            if not a.quiet:
                print("[跑] %s" % os.path.basename(t))
            r = run_file(t, opt)
            ok += 1
            print("[完] %-40s %3d页 均分%.3f 疑%.1f%% %.0fs (%.1fs/页)" % (
                r["stem"][:40], r["pages_done"], r["mean_score"],
                r["suspect_ratio"] * 100, r["seconds"], r["sec_per_page"]))
        except Exception as e:
            fail += 1
            print("[败] %s : %s" % (os.path.basename(t), e))
    print("\n完成 %d，失败 %d" % (ok, fail))


if __name__ == "__main__":
    main()
