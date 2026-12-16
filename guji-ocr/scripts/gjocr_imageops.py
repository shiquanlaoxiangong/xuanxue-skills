# -*- coding: utf-8 -*-
"""图像预处理：读图（PDF/照片）、纠偏、去阴影、二值化。

设计要点
- 不做过度的锐化与插值：古籍笔画细，插值会造出假笔画。
- 二值化用「局部背景归一化 + 自适应阈值」，对光照不均的手机照片同样有效。
- 照片走四角透视矫正；扫描件跳过（避免误裁掉页边批注）。
"""
from __future__ import annotations

import os

import cv2
import numpy as np


# ------------------------------------------------------------------ 读入

def iter_pages(path: str, zoom: float | None = None, dpi: int = 400, only: set | None = None):
    """逐页产出 (page_no, bgr)。PDF 用迭代器，避免整本读进内存。

    only 给定时只渲染这些页（页码从 1 起），其余跳过渲染以省时间。
    """
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        import pymupdf
        doc = pymupdf.open(path)
        try:
            for i, page in enumerate(doc):
                pno = i + 1
                if only is not None and pno not in only:
                    continue
                z = zoom if zoom else _native_zoom(doc, page, dpi)
                pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), alpha=False)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR) if pix.n == 3 else cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
                yield i + 1, img
        finally:
            doc.close()
        return

    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit("读不了这张图：%s" % path)
    yield 1, img


def load_pages(path: str, zoom: float | None = None, dpi: int = 400):
    """一次性读出全部页。只适合少量页，整本请用 iter_pages。"""
    return list(iter_pages(path, zoom=zoom, dpi=dpi))


def page_count(path: str) -> int:
    if os.path.splitext(path)[1].lower() != ".pdf":
        return 1
    import pymupdf
    doc = pymupdf.open(path)
    n = doc.page_count
    doc.close()
    return n


LONG_CAP = 2400        # 渲染长边上限：再大只是把纸纹、断笔、框线一起放大
MIN_LONG = 1200        # 原生长边不足此值才允许补，且最多补到原生的 1.6 倍


def _native_zoom(doc, page, dpi: int) -> float:
    """渲染倍率：以「长边 1200–2400px」为窗口，够就不插值，过大就缩。

    两条实测教训：
      1. 只放大不设上限会毁掉整页。四库文澜阁抄本原生 2600px，被放大到
         5100px 后框线变粗、笔画糊，方向判据把竖排判成横排（h0.73），
         整页切成横条；同一页按原生尺寸渲染时文本完全正常。
      2. 放大不能增加信息。A 书卷上原生 2360x3201，缩到 2400 长边后
         均分 0.962，比原始尺寸的 0.607 高得多——过大反而切字崩。

    窗口上沿 2400 是实测的最优档（卷上 1720/2388 两档均分 0.967/0.962）；
    下沿 1200 只是兜底，常规馆藏扫描件都在窗口内，等同直接用原生。
    """
    pw, ph = page.rect.width, page.rect.height
    if pw < 1 or ph < 1:
        return 2.0
    long_pt = max(pw, ph)
    native = None
    for info in page.get_images(full=True):
        try:
            im = doc.extract_image(info[0])
        except Exception:
            continue
        if im.get("width", 0) > 200:
            native = max(im["width"] / pw, im["height"] / ph)
            break
    if native is None:
        z = min(dpi / 72.0, 4.0)
    else:
        z = native
        if long_pt * native < MIN_LONG:
            z = min(native * 1.6, MIN_LONG / long_pt, 8.0)
    z = min(z, LONG_CAP / long_pt)
    return max(1.0, z)


# ------------------------------------------------------------------ 微角度纠偏

# 页级倾斜是竖排的致命伤，实测同一页：正 561 字／均分 0.961；斜 1.0° 时
# 相邻两列串成一行、同文率掉到 0.80；斜 1.5° 只剩两列、0.11。判定不能用
# 「投影峰均比」——它在 1° 时仅掉 5%，且 0.25° 反而更高，是噪声级。
# 真正有区分度的是「谷底占比」：列间空白占整页宽度的比例。正 0.379、
# 1° 0.228、1.5° 0.156，单调且幅度大，且含义直接（空白被糊掉了）。
VALLEY_LOW = 0.15      # 谷底判据：低于均值 15% 视为「列间空白」
DESKEW_TRIGGER = 0.30  # 谷底占比低于此值才怀疑倾斜
DESKEW_SPAN = 3.0      # 搜索范围 ±3°
DESKEW_COARSE = 0.5
DESKEW_FINE = 0.1
DESKEW_TOP_K = 3
DESKEW_GAIN = 0.03     # 转正后谷底占比至少要好这么多，否则不动


def valley_ratio(bw: np.ndarray) -> float:
    """列间空白宽度占整页宽度的比例。竖排正立时列间是干净的竖向空白带，
    倾斜后空白被字形糊住，这个比例会明显下降。"""
    p = (bw > 0).sum(axis=0).astype(float)
    if p.sum() <= 0:
        return 0.0
    ps = np.convolve(p, np.ones(3) / 3, "same")
    return float((ps < ps.mean() * VALLEY_LOW).mean())


def rotate(img: np.ndarray, ang: float) -> np.ndarray:
    """绕中心微旋转，四周补白（灰度二值补 0），不裁掉任何一角。"""
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), ang, 1.0)
    c, s = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * s + w * c), int(h * c + w * s)
    m[0, 2] += nw / 2.0 - w / 2.0
    m[1, 2] += nh / 2.0 - h / 2.0
    flag = cv2.INTER_NEAREST if img.ndim == 2 else cv2.INTER_CUBIC
    border = 0 if img.ndim == 2 else (255, 255, 255)
    return cv2.warpAffine(img, m, (nw, nh), flags=flag, borderValue=border)


def detect_skew(bw: np.ndarray) -> dict:
    """判页级倾斜角。返回 {angle, before, after, rotated}。

    纪律（照抄别人的失败教训）：结构指标优先，且**转不正就不动**。
    谷底占比没明显变好宁可维持原样，也不为了「看起来纠了」而旋转——
    斜度方向判断错误会把本来好的页转坏，比不纠更糟。
    """
    bw0, _ = remove_border(bw)
    v0 = valley_ratio(bw0)
    out = {"angle": 0.0, "before": round(v0, 3), "after": round(v0, 3),
           "rotated": False}
    if v0 >= DESKEW_TRIGGER:          # 列间空白正常，不必扫
        return out

    coarse = []
    for a in np.arange(-DESKEW_SPAN, DESKEW_SPAN + 1e-9, DESKEW_COARSE):
        b, _ = remove_border(rotate(bw, float(a)))
        coarse.append((valley_ratio(b), float(a)))
    coarse.sort(reverse=True)
    tab = {round(a, 3): v for v, a in coarse}

    def is_peak(a: float, v: float) -> bool:
        """最优角必须是局部极大，不能是「越转越好」的边界端点。

        逐页实测（B 书_1，1328x2328）：
          p18 v0=0.184，+1.0° 升到 0.266，两侧都掉 → 真斜，该转。
          p50 v0=0.145，曲线从 0° 一路单调升到 +3.0°(0.202)，没有峰。
               这种页本来就是正的，任何方向转一点都能让谷底占比变大
               （列间空白被旋转带进更多空白列），转 +3.25° 直接把整页
               转成横条、11 页判 degraded。所以单调型信号一律不认。
        """
        for d in (-1.0, 1.0):
            tgt = a + d
            near = min(tab, key=lambda k: abs(k - tgt))
            if abs(near - tgt) > 0.6:
                continue                      # 邻居在搜索范围外，不参与判断
            if tab[near] >= v - 0.005:        # 邻点不低于本点：不是峰
                return False
        return True

    best = (-1.0, 0.0)
    for _v, a in coarse[:DESKEW_TOP_K]:
        if abs(a) > DESKEW_SPAN - 0.45:       # 边界解不可信，直接弃
            continue
        if not is_peak(a, _v):
            continue
        for aa in np.arange(max(-DESKEW_SPAN, a - DESKEW_FINE * 2.5),
                            min(DESKEW_SPAN, a + DESKEW_FINE * 2.5) + 1e-9,
                            DESKEW_FINE):
            b, _ = remove_border(rotate(bw, float(aa)))
            vv = valley_ratio(b)
            if vv > best[0]:
                best = (vv, float(aa))
        if best[0] > 0:
            break

    v, ang = best
    if v >= 0:                        # 没找到峰时 best 仍是初值，别把它写进报告
        out["after"] = round(v, 3)
    if abs(ang) < 0.05 or v < v0 + DESKEW_GAIN:
        return out
    out["angle"] = round(ang, 2)
    out["rotated"] = True
    return out


# ------------------------------------------------------------------ 照片矫正

def deskew_photo(img: np.ndarray) -> np.ndarray:
    """手机照片：找纸面四角做透视矫正。找不到就返回原图。

    只在判为「照片」时调用。判据：图像有大量非纸色背景（四周不是白/灰）。
    """
    h, w = img.shape[:2]
    scale = 1000.0 / max(h, w)
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else img
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    g = cv2.GaussianBlur(g, (5, 5), 0)
    edges = cv2.Canny(g, 40, 120)
    edges = cv2.dilate(edges, np.ones((5, 5), np.uint8), iterations=2)
    cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return img
    c = max(cnts, key=cv2.contourArea)
    area_ratio = cv2.contourArea(c) / float(small.shape[0] * small.shape[1])
    if area_ratio < 0.45:
        return img
    peri = cv2.arcLength(c, True)
    approx = cv2.approxPolyDP(c, 0.02 * peri, True)
    if len(approx) != 4:
        return img
    pts = approx.reshape(4, 2).astype(np.float32) / (scale if scale < 1 else 1.0)
    # 排序：左上 右上 右下 左下
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    ordered = np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], dtype=np.float32)
    wA = np.linalg.norm(ordered[2] - ordered[3])
    wB = np.linalg.norm(ordered[1] - ordered[0])
    hA = np.linalg.norm(ordered[1] - ordered[2])
    hB = np.linalg.norm(ordered[0] - ordered[3])
    W, H = int(max(wA, wB)), int(max(hA, hB))
    if W < 100 or H < 100:
        return img
    dst = np.array([[0, 0], [W - 1, 0], [W - 1, H - 1], [0, H - 1]], dtype=np.float32)
    m = cv2.getPerspectiveTransform(ordered, dst)
    return cv2.warpPerspective(img, m, (W, H), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


# ------------------------------------------------------------------ 二值化

def binarize(img: np.ndarray, block: int = 41, c: int = 18) -> tuple[np.ndarray, np.ndarray]:
    """返回 (归一化灰度, 二值图)。二值图中墨迹为 255。"""
    if img.ndim == 3:
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        g = img
    # 局部背景：大核中值/高斯估计纸张亮度，相除消除阴影与渐变
    bg = cv2.GaussianBlur(g, (0, 0), max(15, min(g.shape) / 40.0))
    bg[bg < 1] = 1
    norm = cv2.divide(g, bg, scale=255)
    norm = cv2.normalize(norm, None, 0, 255, cv2.NORM_MINMAX)
    b = cv2.adaptiveThreshold(norm, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                              cv2.THRESH_BINARY_INV, block, c)
    # 去孤立噪点，但保留细笔画（只做 2x2 开运算）
    b = cv2.morphologyEx(b, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    b = _drop_specks(b, min_area=18)
    return norm, b


def _drop_specks(b: np.ndarray, min_area: int = 18) -> np.ndarray:
    """删掉极小的孤立连通块。扫描件的灰尘点会污染投影，让列切不开。"""
    n, lab, stats, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    if n <= 1:
        return b
    keep = np.zeros(n, dtype=bool)
    keep[0] = False
    keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_area
    return np.where(keep[lab], b, 0).astype(np.uint8)


def remove_border(b: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """裁掉页面四周的粗黑边框（书影常有），返回 (新图, (x0,y0,x1,y1) 偏移)。"""
    h, w = b.shape
    # 行/列墨量占比
    rp = b.sum(axis=1) / 255.0 / w
    cp = b.sum(axis=0) / 255.0 / h
    def trim(p, thresh=0.55):
        n = len(p)
        a = 0
        while a < n and p[a] > thresh:
            a += 1
        e = n
        while e > a and p[e - 1] > thresh:
            e -= 1
        return a, e
    y0, y1 = trim(rp)
    x0, x1 = trim(cp)
    if y1 - y0 < h * 0.4 or x1 - x0 < w * 0.4:
        return b, (0, 0, w, h)
    return b[y0:y1, x0:x1], (x0, y0, x1, y1)
