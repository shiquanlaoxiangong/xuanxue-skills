# -*- coding: utf-8 -*-
"""版式分析：判横竖、切列/行、切字格、识别夹注。

为什么不用 OCR 的检测框分列
    古籍竖排密排，检测器（DBNet）会把两三列并成一个框，或把一列切成几段，
    于是「按框坐标重排」必然串行、错序。版面几何（投影 + 字格周期）在这类
    规整版式上比神经网络稳得多，且快一个量级。

字格推算
    纯投影切字会吞掉笔画极少的字（一、二、十、丁、八）。古籍是网格排版，
    字距近似恒定，所以改成「按字格周期 DP 切分」：允许切口落在墨迹略高处，
    但要求格高贴近周期，宁可多切一格也不把「一」并进邻字。
"""
from __future__ import annotations

import cv2
import numpy as np


# ------------------------------------------------------------------ 剥离长线

def strip_long_rules(bw: np.ndarray, ratio: float = 0.06) -> tuple[np.ndarray, np.ndarray]:
    """剥离贯穿页面的长直线（界栏、表格框线），返回 (去线图, 线图)。

    不剥离就会切不出列：目录页和表格页的竖线/横线是贯通的，投影上把列间
    空白全填满，整版只剩一个「大列」。

    阈值取页长边 6%：古籍最大单字约 60px，一竖笔到不了 128px（2128 高页），
    所以长线一定比笔画长，不会误删笔画。
    """
    h, w = bw.shape
    kv = max(15, int(h * ratio))
    kh = max(15, int(w * ratio))
    vk = cv2.getStructuringElement(cv2.MORPH_RECT, (1, kv))
    hk = cv2.getStructuringElement(cv2.MORPH_RECT, (kh, 1))
    v = cv2.morphologyEx(bw, cv2.MORPH_OPEN, vk)
    hz = cv2.morphologyEx(bw, cv2.MORPH_OPEN, hk)
    rules = cv2.bitwise_or(v, hz)
    clean = cv2.subtract(bw, rules)
    return clean, rules


# ------------------------------------------------------------------ 版式方向

def _zero_runs(prof: np.ndarray, thr: float) -> list[tuple[int, int]]:
    runs, s = [], None
    for i, v in enumerate(prof):
        if v <= thr:
            if s is None:
                s = i
        elif s is not None:
            runs.append((s, i))
            s = None
    if s is not None:
        runs.append((s, len(prof)))
    return runs


def detect_direction(bw: np.ndarray) -> tuple[str, float]:
    """判竖排/横排。返回 ("v"|"h", 置信度)。

    判据用「切条的细长程度」，不用空白带条数：整页投影时各列的字并不一定
    对齐，y 方向经常没有空白带，按空白带数会判反。方块汉字的字距与列距
    很接近，靠周期也分不开。但切条的形态分得很开：
        竖排 → 沿 x 切出的条，高/宽 可达 20 以上（细长）
        横排 → 沿 y 切出的条，宽/高 可达 15 以上（扁长）
    取两个方向里更极端的那个作答案。

    但必须先把「薄片」剔掉：书影四周的边框线、上下书耳被切条后会得到
    「页宽 × 20px」这种薄片，宽高比 40 以上，一条就能把中位数拉翻。
    实测 A 书卷上（958x1265）：竖排页因上下框线，hy 被拉到 32.5 判成横排，
    整页切碎（n_char 18）；剔掉高度不足页高 2% 的条后 hy 回到 0.97，判对。
    阈值取 2%：正常竖排一列都占页高过半，古籍横排行高也远大于 2%。
    """
    h, w = bw.shape
    min_h = max(3.0, h * 0.02)
    min_w = max(3.0, w * 0.02)
    sx = split_columns(bw, axis=1)     # 沿 x 切：竖排时是列
    sy = split_columns(bw, axis=0)     # 沿 y 切：横排时是行

    def slenderness_x(segs):
        vals = []
        for s in segs:
            if s["kind"] != "text" or s["w"] < min_w:
                continue
            strip = bw[:, s["a"]:s["b"]]
            rows = np.nonzero(strip.sum(axis=1) > 0)[0]
            if len(rows) == 0:
                continue
            span = rows[-1] - rows[0] + 1
            if span < min_h:           # 横向薄片：框线残段，不是一列
                continue
            vals.append(span / max(1, s["w"]))
        return float(np.median(vals)) if vals else 0.0

    def slenderness_y(segs):
        vals = []
        for s in segs:
            if s["kind"] != "text" or s["w"] < min_h:
                continue
            strip = bw[s["a"]:s["b"], :]
            cols = np.nonzero(strip.sum(axis=0) > 0)[0]
            if len(cols) == 0:
                continue
            span = cols[-1] - cols[0] + 1
            if span < min_w:           # 纵向薄片：框线残段，不是一行
                continue
            vals.append(span / max(1, s["w"]))
        return float(np.median(vals)) if vals else 0.0

    vx = slenderness_x(sx)     # 竖排特征
    hy = slenderness_y(sy)     # 横排特征
    if vx >= hy:
        conf = min(1.0, 0.55 + (vx - hy) / max(vx, 1.0))
        return "v", round(max(0.55, conf), 2)
    conf = min(1.0, 0.55 + (hy - vx) / max(hy, 1.0))
    return "h", round(max(0.55, conf), 2)


# ------------------------------------------------------------------ 切列 / 切行

def split_columns(bw: np.ndarray, axis: int = 1) -> list[dict]:
    """切出「文字列」或「文字行」。

    axis=1 → 竖排，按 x 切（返回的列按从右到左排）。
    axis=0 → 横排，按 y 切（返回的行按从上到下排）。

    阈值不好定：密排正文列内几乎处处有墨，稀疏版面（目录、疏行本）某一列
    只有几个字，字侧边缘的墨量很低。用固定阈值，前者会切不开，后者会切碎。
    所以按「严 → 松」试三档，取第一档结果合理的。
    """
    best = []
    for factor in (0.045, 0.015, 0.004):
        segs = _cut_once(bw, axis, factor)
        texts = [s for s in segs if s["kind"] == "text"]
        if not texts:
            best = segs
            continue
        widths = sorted(s["w"] for s in texts)
        med = widths[len(widths) // 2]
        if 3 <= len(texts) <= 46 and med >= 20:
            return segs
        if not best:
            best = segs
    return best


def _cut_once(bw: np.ndarray, axis: int, thr_factor: float) -> list[dict]:
    prof = (bw.sum(axis=0 if axis == 1 else 1) / 255.0)
    n = len(prof)
    span = bw.shape[0] if axis == 1 else bw.shape[1]
    prof = prof / max(1, span)

    segs, s = [], None
    thr = max(0.004, float(prof.max()) * thr_factor)
    for i, v in enumerate(prof):
        if v > thr and s is None:
            s = i
        elif v <= thr and s is not None:
            segs.append((s, i))
            s = None
    if s is not None:
        segs.append((s, n))
    segs = [(a, b) for a, b in segs if b - a >= 6]
    if not segs:
        return []

    widths = np.array([b - a for a, b in segs], dtype=float)
    med = float(np.median(widths))

    # 界栏线：宽度明显窄于中位，且纵向贯通（覆盖率极高）
    cover = []
    for a, b in segs:
        strip = bw[:, a:b] if axis == 1 else bw[a:b, :]
        if axis == 1:
            cov = float((strip.sum(axis=1) > 0).mean())     # 每行是否沾墨
        else:
            cov = float((strip.sum(axis=0) > 0).mean())
        cover.append(cov)
    out = []
    for (a, b), cv_ in zip(segs, cover):
        wa = b - a
        # 界栏：明显窄于正常文字列。覆盖率只作辅助——木刻印线常断续，不能硬卡贯通
        is_rule = wa < med * 0.55 and (cv_ > 0.35 or wa < med * 0.35)
        out.append({"a": a, "b": b, "w": wa, "kind": "rule" if is_rule else "text"})

    if axis == 1:
        out = out[::-1]          # 竖排：从右到左
    return out


def find_gutter(bw: np.ndarray) -> int | None:
    """找对开双页的中缝 x 坐标。找不到返回 None。

    误判代价很高（单页被劈成两半，全文错乱），所以条件卡得严：
    空缝要够宽、位置在页面中部、且两侧墨量相当。
    """
    h, w = bw.shape
    px = (bw.sum(axis=0) / 255.0) / h
    lo, hi = int(w * 0.32), int(w * 0.68)
    best = None
    for a, b in _zero_runs(px, 0.008):
        mid = (a + b) // 2
        if b - a < w * 0.035 or not (lo <= mid <= hi):
            continue
        if best is None or (b - a) > (best[1] - best[0]):
            best = (a, b)
    if best is None:
        return None
    mid = (best[0] + best[1]) // 2
    left_mass = bw[:, :mid].sum()
    right_mass = bw[:, mid:].sum()
    if min(left_mass, right_mass) < bw.size * 0.02:
        return None
    ratio = left_mass / max(1.0, float(right_mass))
    if not (0.45 <= ratio <= 2.2):
        return None
    return mid


def split_gutter(bw: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """对开双页切成 (右页, 左页)，中文书右页在前。无中缝返回 None。"""
    mid = find_gutter(bw)
    if mid is None:
        return None
    return bw[:, mid:], bw[:, :mid]


# ------------------------------------------------------------------ 字格推算

def _smooth(p: np.ndarray, k: int = 3) -> np.ndarray:
    if k <= 1:
        return p
    ker = np.ones(k, dtype=float) / k
    return np.convolve(p, ker, mode="same")


def estimate_pitch(prof: np.ndarray, hint: float) -> float:
    """估计字格周期。hint 一般取列宽。

    先看「前景段（连续墨迹）的高度中位数」：稀疏版面（目录、疏行本）每列
    只有几个字、字间有大空白，前景段高就是真实字高，比列宽靠谱。连续密排
    时前景段会被连成长条，此时不用它，仍以列宽为初值，再用自相关细调。
    """
    n = len(prof)
    hint = max(6.0, hint)
    thr = max(0.010, float(prof.max()) * 0.06)
    runs, s = [], None
    for i, v in enumerate(prof):
        if v > thr and s is None:
            s = i
        elif v <= thr and s is not None:
            runs.append(i - s)
            s = None
    if s is not None:
        runs.append(n - s)
    runs = [r for r in runs if r > 4]
    if runs:
        med_run = float(np.median(runs))
        # 前景段明显短于列宽 → 说明是疏排，字高就是段高
        if 6 <= med_run <= hint * 0.85:
            hint = med_run

    lo, hi = int(hint * 0.65), int(hint * 1.45)
    hi = min(hi, n // 2)
    if hi <= lo + 2:
        return hint
    x = prof - prof.mean()
    ac = np.correlate(x, x, mode="full")[n - 1:]
    ac = ac / (np.abs(ac[0]) + 1e-9)
    band = ac[lo:hi]
    if len(band) == 0:
        return hint
    k = int(np.argmax(band)) + lo
    if ac[k] < 0.15:
        return hint
    return float(k)


def segment_glyphs(col_bw: np.ndarray, pitch_hint: float | None = None,
                   axis: int = 1) -> list[dict]:
    """在一个切条内按字格周期切字。

    axis=1：竖排列（沿 y 切字）；axis=0：横排行（沿 x 切字）。
    返回 [{"a","b","x0","x1","h","w","ratio","ink","suspect"}]。
    """
    if axis == 0:
        col_bw = col_bw.T.copy()
    h, w = col_bw.shape
    prof = (col_bw.sum(axis=1) / 255.0) / max(1, w)
    prof = _smooth(prof, 3)
    n = len(prof)
    if n == 0:
        return []

    # 裁掉首尾空白。阈值按相对量取——稀疏版面的绝对墨量很低，
    # 用固定 0.02 会把整列判成空白，直接切不出字。
    pk = float(prof.max())
    if pk <= 0:
        return []
    edge_thr = max(0.006, pk * 0.05)
    nz = np.nonzero(prof > edge_thr)[0]
    if len(nz) == 0:
        return []
    top, bot = int(nz[0]), int(nz[-1]) + 1
    body = prof[top:bot]
    m = len(body)
    if m < 4:
        return []

    hint = pitch_hint if pitch_hint else float(w)
    pitch = estimate_pitch(body, hint)
    pitch = max(6.0, min(pitch, m))

    mx = float(body.max()) or 1.0
    bn = body / mx

    lo = max(4, int(pitch * 0.42))
    hi = int(pitch * 1.42)
    INF = 1e18
    dp = np.full(m + 1, INF)
    pre = np.zeros(m + 1, dtype=int)
    skip = np.zeros(m + 1, dtype=bool)     # True 表示这一步是「跳过空白」，不算字
    dp[0] = 0.0

    for i in range(1, m + 1):
        best, bi, bskip = INF, -1, False
        # 空白可以逐像素跳过。双行小注、疏行本列内常有超过一格宽的空白，
        # 不允许跨越的话，DP 到不了列尾，整列一个字都切不出来。
        if dp[i - 1] < INF and bn[i - 1] < 0.03:
            best, bi, bskip = dp[i - 1], 1, True
        for L in range(lo, hi + 1):
            j = i - L
            if j < 0:
                break
            if dp[j] >= INF:
                continue
            seg = bn[j:i]
            inkmass = float(seg.sum())
            if inkmass < 0.08:            # 纯空白，不算一格
                continue
            cut_cost = float(bn[j]) * 2.2   # 切口处的墨量
            fill_cost = abs(L - pitch) / pitch * 1.6
            # 格内墨量过少 → 可能是被硬切出来的半格
            sparse = max(0.0, 0.30 - inkmass / max(L, 1)) * 2.0
            cost = dp[j] + cut_cost + fill_cost + sparse
            if cost < best:
                best, bi, bskip = cost, L, False
        dp[i] = best
        pre[i] = bi
        skip[i] = bskip

    if dp[m] >= INF:
        return []
    cuts, i = [], m
    while i > 0 and pre[i] > 0:
        if not skip[i]:
            cuts.append((i - pre[i], i))
        i -= pre[i]
    cuts.reverse()

    # 补救：格高明显超过周期 → 可能是两字被并成一格，查内部有没有墨量谷再二分
    refined = []
    for a, b in cuts:
        refined.extend(_bisect_tall(col_bw, a + top, b + top, pitch))

    out = []
    for ya, yb in refined:
        ph = yb - ya
        sub = col_bw[ya:yb, :]
        cols = np.nonzero((sub.sum(axis=0) > 0))[0]
        if len(cols) == 0:
            continue
        x0, x1 = int(cols[0]), int(cols[-1]) + 1
        pw = x1 - x0
        ratio = pw / max(1, ph)
        ink = float(sub.sum() / 255.0) / max(1, pw * ph)
        # 墨迹的纵向跨度：一横只占几条扫描行，「口」「二」能占大半格。
        # 用它区分「一条线」和「一个字」，单看墨量会把「一」和一横线混为一谈。
        rows_ink = np.nonzero((sub.sum(axis=1) > 0))[0]
        hspan = (rows_ink[-1] - rows_ink[0] + 1) / float(max(1, ph)) if len(rows_ink) else 0.0
        top = (rows_ink[0] / float(max(1, ph))) if len(rows_ink) else 1.0
        out.append({
            "a": ya, "b": yb, "x0": x0, "x1": x1,
            "h": ph, "w": pw, "ratio": round(ratio, 2),
            "ink": round(ink, 3), "hspan": round(hspan, 2),
            "top": round(top, 2),
            "suspect": bool(ratio > 1.35 or ratio < 0.32 or ink < 0.06),
        })

    # 列首/列尾像一条线或近乎空白的格，多半是书脚线、界栏残段，直接丢。
    # 这类格子常被认成「一」「口」，凭空给每列多个字。
    #
    # 「满宽的横条」是版框上边线的断续残段：剥线（strip_long_rules）只能剥
    # 连续的长直线，虚线状的框线会留下断点，切字时正好凑成一格，横跨整个
    # 列宽、墨迹只占格高四五成。实测 A 书卷上 p20：首格 hspan=0.45、
    # w=95（列宽 95）、ink=0.11，被判成「一」；17 页之后几乎每列都多出
    # 一个假「一」，86 页共 237 个（占首字 38%）。
    # 判据取『满宽 + 扁』两个条件同时成立：真的「一」字宽度约 0.7–0.85
    # 列宽，不会满宽，所以不会被误删——这一点比按墨量判更安全。
    def _is_rule_frag(g):
        # 满宽 + 扁 + 贴格顶：三条齐全才是框线残段。
        # 真的「一」字也满宽、也扁，但落在格子中部，不会贴着格顶——
        # 这条「top」是最后一道保险，实测不加它会把「一辰十歲」的「一」删掉。
        return (g["w"] >= w * 0.92 and g["hspan"] < 0.55
                and g["top"] < 0.12)

    while out and len(out) > 2 and (out[0]["ink"] < 0.08 or _is_rule_frag(out[0])):
        out.pop(0)
    while out and len(out) > 2 and (out[-1]["ink"] < 0.08 or _is_rule_frag(out[-1])):
        out.pop()
    return out


def find_dual_split(band: np.ndarray, glyphs: list[dict]) -> int | None:
    """列级双行夹注检测：返回把该列一分为二的 x 坐标，不是夹注返回 None。

    逐格判夹注极易误判——「則」「順」「行」中间也有贯通竖缝，一拆就废。
    但夹注是**整列版式**：同一列里绝大多数格子都在同一个 x 位置有竖缝。
    正常的正文列不会这样，每个字的结构都不同。所以判据放在「整列一致性」上：
    过半的格子有缝，且这些缝的位置互相差不超过 3px。
    """
    if len(glyphs) < 5:
        return None
    w = band.shape[1]
    lo, hi = int(w * 0.30), int(w * 0.70)
    if hi - lo < 6:
        return None
    sample = glyphs[:40]
    pos = []
    for g in sample:
        sub = band[g["a"]:g["b"], :]
        if sub.size == 0 or sub.shape[0] < 6:
            continue
        cp = sub.sum(axis=0) / 255.0 / float(sub.shape[0])
        idx = lo + int(np.argmin(cp[lo:hi]))
        if float(cp[idx]) < 0.05:
            pos.append(idx)
    if len(pos) < max(5, int(0.55 * len(sample))):
        return None
    x = int(np.median(pos))
    close = sum(1 for p in pos if abs(p - x) <= 3)
    if close < 0.7 * len(pos):
        return None
    return x


def _bisect_tall(col_bw: np.ndarray, a: int, b: int, pitch: float) -> list[tuple[int, int]]:
    """一格高过 1.45 倍周期时，找最深的内部墨量谷，能分成两格就分。"""
    ph = b - a
    if ph <= pitch * 1.45:
        return [(a, b)]
    sub = col_bw[a:b, :]
    prof = _smooth((sub.sum(axis=1) / 255.0) / max(1, sub.shape[1]), 3)
    lo, hi = int(ph * 0.38), int(ph * 0.62)
    if hi <= lo:
        return [(a, b)]
    k = int(np.argmin(prof[lo:hi])) + lo
    if prof[k] > 0.10:          # 谷不够深，可能是上下结构的字，不切
        return [(a, b)]
    return [(a, a + k), (a + k, b)]
