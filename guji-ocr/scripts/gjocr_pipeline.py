# -*- coding: utf-8 -*-
"""串起整条流水线：页面 → 文本。

流程
    1 去阴影、二值化、裁书框、剥离界栏长线
    2 判横排/竖排
    3 切列（竖）或切行（横），剔掉界栏细线
    4 列内按字格周期切字
    5 逐字取字形图 → 按阅读序拼成一行 → 识别
    6 组装：竖排从右到左、列内自上而下；横排自上而下、行内自左而右

输出
    每页一条记录：列坐标、每列文本、每字置信度、可疑字位置、页级质量标记。
"""
from __future__ import annotations

import cv2
import numpy as np

import gjocr_imageops as imageops
import gjocr_layout as layout
from gjocr_engine import Recognizer, dual_boxes, split_dual

CHUNK = 18          # 每次送识别的字数：18×96px 约 1900px，逼近模型 2000 上限


def _glyph_img(band: np.ndarray, g: dict, axis: int, pad: int = 2,
               gray: np.ndarray | None = None) -> np.ndarray:
    """从列条里取出字形小图（墨为亮），带少量留白。

    g 的 a/b 是沿排列方向的坐标，x0/x1 是横跨方向的坐标，都相对 band。
    gray 给定时从灰度图取字形（切字仍用二值图的坐标），用于对比
    「二值图送识别」与「灰度归一图送识别」——木刻断笔多，二值容易把
    笔画打断，但也不能想当然，得实测。
    """
    src = band if gray is None else gray
    if axis == 1:
        y0 = max(0, g["a"] - pad)
        y1 = min(src.shape[0], g["b"] + pad)
        x0 = max(0, g["x0"] - pad)
        x1 = min(src.shape[1], g["x1"] + pad)
        return src[y0:y1, x0:x1]
    x0 = max(0, g["a"] - pad)
    x1 = min(src.shape[1], g["b"] + pad)
    y0 = max(0, g["x0"] - pad)
    y1 = min(src.shape[0], g["x1"] + pad)
    return src[y0:y1, x0:x1]


def _read_band(band: np.ndarray, x_abs: int, width: int, kind_hint: str,
               axis: int, rec: Recognizer, min_score: float,
               use_dual: bool = False, gray: np.ndarray | None = None) -> dict | None:
    """识别一个列条（或行条），返回该列的记录。"""
    if band.size == 0:
        return None
    pitch_hint = float(width)
    glyphs = layout.segment_glyphs(band, pitch_hint=pitch_hint, axis=axis)
    if not glyphs:
        return None
    # 大字（标题、经文抬头）字高会明显超过列宽，按列宽当周期会切错，
    # 用实测字高回填再切一遍。
    if len(glyphs) >= 3:
        mh = float(np.median([g["h"] for g in glyphs]))
        if mh > pitch_hint * 1.15:
            again = layout.segment_glyphs(band, pitch_hint=mh * 0.96, axis=axis)
            if again and len(again) < len(glyphs):
                glyphs = again

    texts, scores, flags, suspects = [], [], [], []
    # 整列都是扁条 → 这不是文字列，是书耳、版框残段、界栏。
    # 竖排一个方块字的字高约等于列宽（0.6–1.2），一列里字高中位数
    # 不到列宽三分之一，只能是线条。实测 A 书卷下 p10 最右那条：
    # 67 格、每格高 7px、列宽 67，整列被认成「一一一一…」，
    # 每页给正文塞进一个字。单格判据挡不住（hspan 0.57 刚好越过 0.55），
    # 放到「整列」这一层看就毫无歧义。
    is_rule_col = False
    if axis == 1 and len(glyphs) >= 3:
        if float(np.median([g["h"] for g in glyphs])) < width * 0.35:
            is_rule_col = True
    buf, buf_meta = [], []
    n_done = [0]          # 已拼入的字符数，用于把行内位置换成列内位置

    def flush():
        if not buf:
            return
        strip = Recognizer.build_strip(buf)
        r = rec.read_strip(strip, min_score=min_score)
        t = r["text"]
        sc = r["score"]
        # 差一个字很常见（多认/漏认一个），差到 2 个以上才算「整段不可信」
        aligned = abs(len(t) - len(buf_meta)) <= 1
        texts.append(t)
        scores.append(sc)
        for i, m in enumerate(buf_meta):
            suspicious = bool(m["suspect"])
            if aligned and i in r["diff"]:
                suspicious = True
            flags.append({"a": m["a"], "b": m["b"], "suspect": suspicious})
        if r["diff"]:
            for i in r["diff"]:
                if aligned and i < len(buf_meta):
                    suspects.append({
                        "pos": n_done[0] + i,
                        "a": int(buf_meta[i]["a"]), "b": int(buf_meta[i]["b"]),
                    })
                else:
                    # 长度对不上，只能给整段区间
                    suspects.append({
                        "pos": n_done[0], "a": int(buf_meta[0]["a"]),
                        "b": int(buf_meta[-1]["b"]), "coarse": True,
                    })
        n_done[0] += len(t)
        buf.clear()
        buf_meta.clear()

    # 先按 CHUNK 分块，尾块过短就并进前一块——3、4 个字的短行识别
    # 很不稳，常把字数读错，反而毁掉整列的字符对齐。
    imgs_meta = []
    for g in glyphs:
        gi = _glyph_img(band, g, axis)                 # 二值：切字与判据都在它上面做
        gimg = _glyph_img(band, g, axis, gray=gray) if gray is not None else gi
        if gi.size == 0 or gimg.size == 0:
            continue
        # 只在格子明显宽扁（一格里挤了左右两个字）时才查格内夹注。
        # 正常汉字宽高比约 1，不会误触。判据用二值图，取图用灰度图。
        bx = dual_boxes(gi) if (use_dual and g.get("ratio", 1.0) > 1.7) else None
        if bx:
            # 格内夹注：先右后左，与整页列序一致
            (l0, l1), (r0, r1) = bx
            for part in (gimg[:, r0:r1], gimg[:, l0:l1]):
                imgs_meta.append((part, {"a": g["a"], "b": g["b"], "suspect": False}))
        else:
            imgs_meta.append((gimg, {"a": g["a"], "b": g["b"], "suspect": g["suspect"]}))

    if not imgs_meta:
        return None
    chunks = [imgs_meta[i:i + CHUNK] for i in range(0, len(imgs_meta), CHUNK)]
    if len(chunks) >= 2 and len(chunks[-1]) < 5:
        chunks[-2] = chunks[-2] + chunks[-1]
        chunks.pop()

    for block in chunks:
        for gi, meta in block:
            buf.append(gi)
            buf_meta.append(meta)
        flush()

    text = "".join(texts)
    if not text.strip():
        return None
    # 同一字位可能被多段重复登记，去重后按位置排序
    uniq = {}
    for s in suspects:
        uniq[(s["pos"], s["a"])] = s
    suspects = [uniq[k] for k in sorted(uniq)]

    col_score = round(float(np.mean(scores)) if scores else 0.0, 3)
    kind = kind_hint
    if is_rule_col:
        kind = "margin"        # 整列扁条：书耳、版框残段、界栏，不是正文
    elif col_score < 0.55:
        kind = "margin"        # 版心、书耳、藏书印：认不准且不是正文
    elif kind == "text" and col_score < 0.78 and len(text) >= 3:
        # 分数不够低、但认出来的东西根本不是汉字：扫描污点、界栏残段、
        # 书耳花边被切成一列。实测卷上 p36 有一列认成「-=141」、分数 0.57，
        # 单看分数会漏进去污染正文。正文列汉字占比几乎总是接近 1，
        # 取 0.5 作界，只在低分列上判，不会误伤劣质正文。
        han = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
        if han < len(text) * 0.5:
            kind = "margin"
    return {
        "x": int(x_abs),
        "w": int(width),
        "kind": kind,
        "n_glyph": len(glyphs),
        "text": text,
        "score": col_score,
        "flags": flags,
        "suspects": suspects,
    }


def process_page(img: np.ndarray, rec: Recognizer, page_no: int = 0,
                 do_deskew: bool = False, min_score: float = 0.86,
                 use_dual: bool = True, fix_skew: bool = True,
                 glyph_gray: bool = False, force_dir: str | None = None,
                 two_page: bool = True) -> dict:
    """force_dir: "v" 强制竖排、"h" 强制横排、None 自动判。

    为什么需要强制：detect_direction 靠「切条细长程度」的中位数。排印本
    常把一条命例排成横长方框（十来列、每列三十来字），框本身是横的，
    框内却是竖排。这类页自动判必判成横排，整页读成横向串字。
    先验明确时（整本统一版式）直接指定，比调阈值稳。

    two_page=False 关掉中缝切分：已经手工切好的单框页，若再找一次中缝，
    框内列间空白会被当成装订线，十来列被劈成两半。
    """
    if do_deskew:
        img = imageops.deskew_photo(img)

    norm, bw = imageops.binarize(img)

    # 页级倾斜：竖排斜 1° 就会串列，正 561 字掉到同文率 0.80，斜 1.5° 基本崩。
    # 判据见 imageops.detect_skew；只在可疑页触发，正页零开销。
    skew = {"angle": 0.0, "before": 0.0, "after": 0.0, "rotated": False}
    if fix_skew:
        skew = imageops.detect_skew(bw)
        if skew["rotated"]:
            img = imageops.rotate(img, skew["angle"])
            norm, bw = imageops.binarize(img)

    bw, (ox, oy, _, _) = imageops.remove_border(bw)
    # 灰度字形源（墨为亮）。norm 是局部背景归一后的灰度，纸亮墨暗，取反即可
    ink = None
    if glyph_gray:
        ink = 255 - norm[oy:oy + bw.shape[0], ox:ox + bw.shape[1]]

    # 界栏与表格线：切列时必须在「无线图」上做，否则投影分不出列；
    # 剥线过头（墨量掉太多）就退回原图。
    clean, _rules = layout.strip_long_rules(bw)
    lay = clean if clean.mean() > bw.mean() * 0.35 else bw

    # 双页：先切开，右半在前。中缝在「无线图」上找，坐标对两张图通用。
    mid = layout.find_gutter(lay) if two_page else None
    regions = [(mid, lay.shape[1]), (0, mid)] if mid else [(0, lay.shape[1])]

    cols_out = []
    dirs = []
    for rx0, rx1 in regions:
        sub = lay[:, rx0:rx1]
        gsub = ink[:, rx0:rx1] if ink is not None else None
        # 方向必须在「半页」上判。对开双页整张图沿 y 切出的横条横跨两页，
        # 宽高比凭空放大一倍，竖排页会被判成横排、整页切成碎片
        # （某命书影印本：p13 侥幸判对，p14/p15 判横排，输出三十来个字）。
        if force_dir:
            direction, dconf = force_dir, 1.0
        else:
            direction, dconf = layout.detect_direction(bw[:, rx0:rx1])
        axis = 1 if direction == "v" else 0
        dirs.append((direction, dconf))
        for c in layout.split_columns(sub, axis=axis):
            if c["kind"] == "rule":
                continue
            band = sub[:, c["a"]:c["b"]] if axis == 1 else sub[c["a"]:c["b"], :]
            if band.size == 0:
                continue
            gband = None
            if gsub is not None:
                gband = gsub[:, c["a"]:c["b"]] if axis == 1 else gsub[c["a"]:c["b"], :]

            # 列级夹注检测：整列多数字格在同一位置有贯通竖缝，就拆成右、左两行
            xsplit = None
            if use_dual and axis == 1:
                probe = layout.segment_glyphs(band, pitch_hint=c["w"], axis=axis)
                if probe:
                    xsplit = layout.find_dual_split(band, probe)

            if xsplit:
                # 古籍双行小注：先读右行整列，再读左行整列
                right = band[:, xsplit:]
                left = band[:, :xsplit]
                r1 = _read_band(right, c["a"] + xsplit, right.shape[1], "note",
                                axis, rec, min_score, use_dual=True,
                                gray=gband[:, xsplit:] if gband is not None else None)
                r2 = _read_band(left, c["a"], left.shape[1], "note",
                                axis, rec, min_score, use_dual=True,
                                gray=gband[:, :xsplit] if gband is not None else None)
                cols_out.extend([x for x in (r1, r2) if x])
            else:
                r = _read_band(band, c["a"], c["w"], "text", axis, rec,
                               min_score, use_dual=use_dual, gray=gband)
                if r:
                    cols_out.append(r)

    # 页均分只算正文列。夹注（note）本来就难认，混进来会把整页判成劣质。
    texts_out = [c for c in cols_out if c["kind"] == "text"]
    notes = [c for c in cols_out if c["kind"] == "note"]
    total = sum(len(c["text"]) for c in texts_out) + sum(len(c["text"]) for c in notes)
    mean = float(np.mean([c["score"] for c in texts_out])) if texts_out else (
        float(np.mean([c["score"] for c in notes])) if notes else 0.0)

    # 页级质量门：把「不支持 / 识别失败」的页明确标出来，别拿乱码冒充结果。
    # 已知不支持：横排历表、表格页（本工具按竖排列格设计）。这类页输出一堆
    # 看似有字实则无意义的串，比空页更危险。
    degraded, reason = False, ""
    if not texts_out:
        degraded, reason = True, "未切出文字列"
    elif mean < 0.72:
        degraded, reason = True, "均分 %.2f 过低，版式可能不受支持" % mean
    else:
        per_col = total / max(1, len(texts_out))
        if per_col < 3.0:
            degraded, reason = True, "每列不足 3 字，切列可能失败"
        elif len(texts_out) == 1 and total > 60:
            degraded, reason = True, "整页只剩一列，版式可能不受支持"

    # 报告层：两半页方向不一致时取多数，平手取置信度高的那半。
    if dirs:
        n_v = sum(1 for d, _ in dirs if d == "v")
        direction = "v" if n_v * 2 >= len(dirs) else "h"
        dconf = max(c for d, c in dirs if d == direction)
    else:
        direction, dconf = "v", 0.0
    axis = 1 if direction == "v" else 0

    return {
        "page": page_no,
        "size": [int(bw.shape[1]), int(bw.shape[0])],
        "direction": "竖排" if axis == 1 else "横排",
        "dir_conf": round(dconf, 2),
        "dir_forced": force_dir or "",
        "two_page": bool(mid),
        "n_col": len(cols_out),
        "n_char": total,
        "score": round(mean, 3),
        "degraded": degraded,
        "degraded_reason": reason,
        "skew": skew,
        "cols": cols_out,
    }


def page_text(rec_out: dict, sep: str = "\n", mark: bool = True,
              include_margin: bool = True) -> str:
    """按列一行的形式给文本，便于逐列核对。mark 时在行尾标出可疑字位置。

    标注一律用纯 ASCII（|MARGIN|、|c0.80|、|s1,5|）。原先用〔〕包裹中文标注，
    下游只要做一次「删非汉字」，标注里的「列分」「疑字序」「版心杂字」就会
    留在正文里，凭空造出成片假错字——互校阶段已经因此误判过一整轮。
    """
    lines = []
    for c in rec_out["cols"]:
        if c.get("kind") == "margin" and not include_margin:
            continue
        pre = ""
        if c.get("kind") == "margin":
            pre = "|MARGIN|"          # 版心、书耳、藏书印，不计入正文
        elif c.get("kind") == "note":
            pre = "|NOTE|"            # 双行夹注
        tags = []
        if c["score"] < 0.86:
            tags.append("c%.2f" % c["score"])
        if mark and c.get("suspects"):
            pos = sorted({s["pos"] + 1 for s in c["suspects"] if not s.get("coarse")})
            if pos:
                tags.append("s" + ",".join(str(p) for p in pos[:12])
                            + ("," if len(pos) > 12 else ""))
            if any(s.get("coarse") for s in c["suspects"]):
                tags.append("whole")
        line = pre + c["text"]
        if tags:
            line += " |" + "|".join(tags) + "|"
        lines.append(line)
    return sep.join(lines)
