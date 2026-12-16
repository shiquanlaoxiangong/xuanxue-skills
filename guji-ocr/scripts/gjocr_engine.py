# -*- coding: utf-8 -*-
"""识别层：把切好的字拼成一行再送识别。

为什么拼行而不旋转
    实测 PP-OCRv6 small/medium、PP-OCRv5 server、ch_doc v4 server 对「整列
    旋转 90°」的输入一律输出空串（分数 0.0）。这些模型只认正立横排，所以
    唯一可行的路径是：竖排逐字切出 → 按原序水平拼接 → 当横排整行识别。
    好处是保住了字与字的上下文，且字序由几何决定，不靠模型猜。
"""
from __future__ import annotations

import cv2
import numpy as np

from rapidocr import ModelType, OCRVersion, RapidOCR

# 模型档位：名字 → 参数。medium 是精度/速度的平衡点，server 作复核。
CROSS_CHECK = True   # 双尺度逐字比对，CLI 可关

_PROFILES = {
    "v6s": {"Global.use_det": False, "Global.use_cls": False, "Global.return_word_box": True,
            "Rec.ocr_version": OCRVersion.PPOCRV6, "Rec.model_type": ModelType.SMALL},
    "v6m": {"Global.use_det": False, "Global.use_cls": False, "Global.return_word_box": True,
            "Rec.ocr_version": OCRVersion.PPOCRV6, "Rec.model_type": ModelType.MEDIUM},
    "v5s": {"Global.use_det": False, "Global.use_cls": False, "Global.return_word_box": True,
            "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.SERVER},
    "cht": {"Global.use_det": False, "Global.use_cls": False, "Global.return_word_box": True,
            "Rec.ocr_version": OCRVersion.PPOCRV4, "Rec.model_type": ModelType.MOBILE,
            "Rec.lang_type": "chinese_cht"},
}


class Recognizer:
    def __init__(self, primary: str = "v6s", verify: str | None = None, quiet: bool = True):
        self.engines: dict[str, RapidOCR] = {}
        self.primary = primary
        self.verify = verify
        self.quiet = quiet
        self._get(primary)

    def _get(self, name: str) -> RapidOCR:
        if name not in self.engines:
            if name not in _PROFILES:
                raise SystemExit("未知模型档位：%s（可选 %s）" % (name, "/".join(_PROFILES)))
            self.engines[name] = RapidOCR(params=_PROFILES[name])
        return self.engines[name]

    # ---------------------------------------------------------- 拼行

    @staticmethod
    def build_strip(glyphs: list[np.ndarray], height: int = 96, gap_ratio: float = 0.16) -> np.ndarray:
        """把若干字形图（灰度，墨为白）拼成一行：白底黑字。"""
        gap = max(4, int(height * gap_ratio))
        scaled = []
        for g in glyphs:
            gh, gw = g.shape[:2]
            if gh == 0 or gw == 0:
                continue
            k = height / float(gh)
            nw = max(3, int(round(gw * k)))
            scaled.append(cv2.resize(g, (nw, height), interpolation=cv2.INTER_CUBIC))
        if not scaled:
            return np.full((height + 16, height + 16), 255, np.uint8)
        wt = sum(s.shape[1] for s in scaled) + gap * (len(scaled) + 1)
        canvas = np.full((height, wt), 255, np.uint8)
        x = gap
        for s in scaled:
            canvas[:, x:x + s.shape[1]] = 255 - s     # 墨为白 → 反成黑字白底
            x += s.shape[1] + gap
        pad = np.full((12, canvas.shape[1], ), 255, np.uint8)
        return np.vstack([pad, canvas, pad])

    # ---------------------------------------------------------- 单行

    def _once(self, name: str, strip: np.ndarray) -> tuple[str, float, list]:
        """识别一行，返回 (文本, 整行分, 逐字分)。

        PP-OCR 的 word_results[0].confs 给出每个字的置信度，这是定位可疑字
        最可靠的信号——整行 0.98 的行里，个别字仍可能只有 0.9，而恰恰是那几个
        字错。比「换尺度再比一遍」精准得多，也不多花时间。
        """
        img = cv2.cvtColor(strip, cv2.COLOR_GRAY2BGR) if strip.ndim == 2 else strip
        try:
            out = self._get(name)(img)
        except Exception:
            return "", 0.0, []
        txts = getattr(out, "txts", None) or ()
        scores = getattr(out, "scores", None) or ()
        if not txts:
            return "", 0.0, []
        text = txts[0]
        line_score = float(scores[0]) if len(scores) else 0.0
        confs: list = []
        wr = getattr(out, "word_results", None)
        if wr:
            try:
                c = list(wr[0].confs or [])
                if len(c) == len(text):
                    confs = [float(x) for x in c]
            except Exception:
                confs = []
        return text, line_score, confs

    def read_strip(self, strip: np.ndarray, min_score: float = 0.86,
                   cross_check: bool | None = None) -> dict:
        """识别一行。返回 {"text","score","diff","how"}。

        diff 是「可疑字」在行内的下标。判据优先用字级置信度：取行内中位数
        作基准，低于 median-0.04 且低于 0.97 的字标出。整行分数低（<0.8）
        时才补跑 128 尺度兜底，并用两次结果的不一致位点并进 diff。
        """
        if cross_check is None:
            cross_check = CROSS_CHECK
        text, score, confs = self._once(self.primary, strip)
        diff: list[int] = []
        how = "%s@96" % self.primary

        if confs:
            # 实测：正确字多在 0.99 以上，错字常落在 0.90–0.95。取 0.95 作线，
            # 标出约 8% 的字，能覆盖绝大多数真错字，人工量仍只剩十分之一。
            med = float(np.median(confs))
            thr = min(0.93, med)
            diff = [i for i, c in enumerate(confs) if c < thr]

        # 整行分明显低，换尺度复核；结果不一致处也算可疑
        if score < 0.80 or (cross_check and not confs):
            h, w = strip.shape[:2]
            k = 128 / float(h)
            s2 = cv2.resize(strip, (max(8, int(w * k)), 128), interpolation=cv2.INTER_CUBIC)
            t2, sc2, c2 = self._once(self.primary, s2)
            if t2:
                if len(t2) == len(text):
                    mismatch = {i for i, (a, b) in enumerate(zip(text, t2)) if a != b}
                    diff = sorted(set(diff) | mismatch)
                    if sc2 > score + 0.03:
                        text, score, confs = t2, sc2, c2
                        how = "%s@128" % self.primary
                elif sc2 > score + 0.05:
                    text, score, how = t2, sc2, "%s@128" % self.primary
                    diff = list(range(len(t2)))

        if self.verify and score < 0.82:
            h, w = strip.shape[:2]
            k = 96 / float(h)
            s3 = cv2.resize(strip, (max(8, int(w * k)), 96), interpolation=cv2.INTER_CUBIC)
            tv, sv, cv_ = self._once(self.verify, s3)
            if sv > score + 0.06 and len(tv) == len(text):
                diff = sorted({i for i, (a, b) in enumerate(zip(text, tv)) if a != b})
                text, score, how = tv, sv, self.verify + "@96"

        return {"text": text, "score": score, "diff": diff, "how": how}


def dual_boxes(glyph_bw: np.ndarray) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """判一格内是否双行小注，返回 (左行, 右行) 的列区间。

    判据必须在二值图上做：灰度图带纸纹与噪点，竖缝判据 cp[idx] 变松，
    几乎每个字都会被拆成两半（实测字数 276→379、同文率 0.53）。
    所以这里只出「区间」，取图交给调用方，灰度源也能按同一区间裁。
    """
    h, w = glyph_bw.shape
    if w < 16 or h < 8:
        return None
    cp = (glyph_bw.sum(axis=0) / 255.0) / max(1, h)     # 每列的纵向墨占比
    lo, hi = int(w * 0.32), int(w * 0.68)
    if hi <= lo:
        return None
    idx = lo + int(np.argmin(cp[lo:hi]))
    # 分界线本身必须几乎无墨，否则是笔画缝，不是两行
    if cp[idx] > 0.04:
        return None
    left = glyph_bw[:, :idx]
    right = glyph_bw[:, idx + 1:]
    lm = float(left.sum()) / 255.0
    rm = float(right.sum()) / 255.0
    if lm < h * 0.10 or rm < h * 0.10:
        return None
    # 两半须各自纵向贯通（双行小注的两行都写满格高）
    lcover = float((left.sum(axis=1) > 0).mean())
    rcover = float((right.sum(axis=1) > 0).mean())
    if lcover < 0.45 or rcover < 0.45:
        return None
    ratio = lm / max(1.0, rm)
    if not (0.45 <= ratio <= 2.2):
        return None
    lw = np.nonzero(left.sum(axis=0) > 0)[0]
    rw = np.nonzero(right.sum(axis=0) > 0)[0]
    if len(lw) == 0 or len(rw) == 0:
        return None
    # 两半各占格宽的三成以上，才像「两行字」而不是「字的两个部件」
    if (lw[-1] - lw[0] + 1) < w * 0.28 or (rw[-1] - rw[0] + 1) < w * 0.28:
        return None
    # rw 是相对 right（起点 idx+1）的坐标，返回前要换回整格的绝对坐标
    off = idx + 1
    return (int(lw[0]), int(lw[-1] + 1)), (int(rw[0] + off), int(rw[-1] + 1 + off))


def split_dual(glyph_bw: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """检测一格内是否为双行小注；是则切出 (右行, 左行)。

    竖排夹注的读法是先右后左，与整页列序一致。

    极易误判：左右结构的字（則、順、行、好）中间也有空隙，一拆就废
    （「則」變「貝」）。所以要求分界线是一条「自上而下基本无墨」的竖线，
    而不是笔画之间的缝；再要求两半墨量相当、各自都占满格高。
    """
    bx = dual_boxes(glyph_bw)
    if not bx:
        return None
    (l0, l1), (r0, r1) = bx
    return glyph_bw[:, r0:r1], glyph_bw[:, l0:l1]
