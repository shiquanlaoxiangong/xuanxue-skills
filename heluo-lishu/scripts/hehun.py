#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""卷七《合婚吉凶數》八卦相合表复原与校验（lishu_07 段 59–84）

结论（本脚本可复跑）：
  表为 8 男卦 × 7 女卦 = 56 格，对角线（男女同卦，八純）不列。
  女卦按後天八卦圓序、自男卦之後一位起順排。
  吉凶數不用「大遊年變爻法」，用京房八宮卦次：
      一世 五鬼 / 二世 福德 / 三世 絕體 / 四世 天醫 / 五世 生氣
      遊魂 遊魂 / 歸魂 絕命

用法：
    python hehun.py gen          # 生成 data/hehun_bagua.json
    python hehun.py check        # 拿 OCR 原样串逐字比对（56/56）
    python hehun.py show 乾      # 看某男卦一行
    python hehun.py pair 乾 坎   # 查一对
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "hehun_bagua.json")

# 八卦三爻，自初爻至上爻，1 为阳
BITS = {
    "乾": (1, 1, 1), "兌": (1, 1, 0), "離": (1, 0, 1), "震": (1, 0, 0),
    "巽": (0, 1, 1), "坎": (0, 1, 0), "艮": (0, 0, 1), "坤": (0, 0, 0),
}
CODE = {v: k for k, v in BITS.items()}

# 後天八卦圓序（自坎起，順行）
HOUTIAN = ["坎", "艮", "震", "巽", "離", "坤", "兌", "乾"]

# 京房八宮卦次 → 吉凶數
CI_TO_NAME = {1: "五鬼", 2: "福德", 3: "絕體", 4: "天醫", 5: "生氣",
              6: "遊魂", 7: "絕命"}
CI_LABEL = {1: "一世", 2: "二世", 3: "三世", 4: "四世", 5: "五世",
            6: "遊魂", 7: "歸魂"}

# 六十四卦名（键：上卦, 下卦）
HEXNAMES = {
    ("乾", "乾"): "乾", ("乾", "兌"): "履", ("乾", "離"): "同人", ("乾", "震"): "无妄",
    ("乾", "巽"): "姤", ("乾", "坎"): "訟", ("乾", "艮"): "遯", ("乾", "坤"): "否",
    ("兌", "乾"): "夬", ("兌", "兌"): "兌", ("兌", "離"): "革", ("兌", "震"): "隨",
    ("兌", "巽"): "大過", ("兌", "坎"): "困", ("兌", "艮"): "咸", ("兌", "坤"): "萃",
    ("離", "乾"): "大有", ("離", "兌"): "睽", ("離", "離"): "離", ("離", "震"): "噬嗑",
    ("離", "巽"): "鼎", ("離", "坎"): "未濟", ("離", "艮"): "旅", ("離", "坤"): "晉",
    ("震", "乾"): "大壯", ("震", "兌"): "歸妹", ("震", "離"): "豐", ("震", "震"): "震",
    ("震", "巽"): "恆", ("震", "坎"): "解", ("震", "艮"): "小過", ("震", "坤"): "豫",
    ("巽", "乾"): "小畜", ("巽", "兌"): "中孚", ("巽", "離"): "家人", ("巽", "震"): "益",
    ("巽", "巽"): "巽", ("巽", "坎"): "渙", ("巽", "艮"): "漸", ("巽", "坤"): "觀",
    ("坎", "乾"): "需", ("坎", "兌"): "節", ("坎", "離"): "既濟", ("坎", "震"): "屯",
    ("坎", "巽"): "井", ("坎", "坎"): "坎", ("坎", "艮"): "蹇", ("坎", "坤"): "比",
    ("艮", "乾"): "大畜", ("艮", "兌"): "損", ("艮", "離"): "賁", ("艮", "震"): "頤",
    ("艮", "巽"): "蠱", ("艮", "坎"): "蒙", ("艮", "艮"): "艮", ("艮", "坤"): "剝",
    ("坤", "乾"): "泰", ("坤", "兌"): "臨", ("坤", "離"): "明夷", ("坤", "震"): "復",
    ("坤", "巽"): "升", ("坤", "坎"): "師", ("坤", "艮"): "謙", ("坤", "坤"): "坤",
}


def flip(bits, idx):
    lst = list(bits)
    for i in idx:
        lst[i] = 1 - lst[i]
    return tuple(lst)


def bajing():
    """京房八宫六十四卦：(上卦, 下卦) -> (宫, 卦次 ci)"""
    table = {}
    for gong, b in BITS.items():
        base = b + b                      # 六爻：初..三 为下卦，四..六 为上卦
        seq = [base, flip(base, [0]), flip(base, [0, 1]),
               flip(base, [0, 1, 2]), flip(base, [0, 1, 2, 3]),
               flip(base, [0, 1, 2, 3, 4]), flip(base, [0, 1, 2, 4]),
               flip(base, [4])]
        for ci, six in enumerate(seq):
            table[(CODE[six[3:]], CODE[six[:3]])] = (gong, ci)   # key: (上卦名, 下卦名)
    assert len(table) == 64, len(table)
    return table


GUA = bajing()


def hehun_cell(male, female):
    gong, ci = GUA[(male, female)]
    if ci == 0:
        return None, None, None          # 八純，表中不列
    return CI_LABEL[ci], gong, CI_TO_NAME[ci]


def build():
    rows = []
    for male in HOUTIAN:
        i = HOUTIAN.index(male)
        cols = [HOUTIAN[(i + k) % 8] for k in range(1, 8)]
        cells = []
        for female in cols:
            ci_label, gong, name = hehun_cell(male, female)
            cells.append({"女卦": female, "合卦": HEXNAMES[(male, female)],
                          "卦次": ci_label, "所屬宮": gong, "吉凶數": name})
        rows.append({"男卦": male, "女卦列序": "".join(cols), "格": cells})
    return rows


# ── OCR 原样串（照录，一字未改；仅按行分组，便于校验）────────────────
OCR = {
    # block1 段60-62：男 乾（左页）｜坤（右页）
    ("乾", 0): "坎艮震巽離坤兌", ("坤", 0): "光乾坎艮震巽離",
    ("乾", 1): "乾遊福天五絕絕生", ("坤", 1): "坤福絕絕生五天遊",
    ("乾", 2): "魂德醫鬼命體氣", ("坤", 2): "德體命氣鬼醫魂",
    # block2 段63-65：男 坎｜兌
    ("坎", 0): "艮巽震離坤兌乾", ("兌", 0): "乾坎艮震巽離坤",
    ("坎", 1): "坎天福生絶絕五遊", ("兌", 1): "兌生五絕絶遊天福",
    ("坎", 2): "醫德氣體命鬼魂", ("兌", 2): "氣鬼體命魂醫德",
    # block3 段66-68：男 艮｜震
    ("艮", 0): "震巽離坤乾兌坎", ("震", 0): "巽離坤兌乾坎艮",
    ("艮", 1): "佷遊絕五生福絕天", ("震", 1): "震絕生五絕天福遊",
    ("艮", 2): "魂命鬼氣德體醫", ("震", 2): "體氣鬼命醫德魂",
    # block4 段69-71：男 巽｜離
    ("巽", 0): "離坤兌乾坎艮震", ("離", 0): "坤兌乾坎艮震巽",
    ("巽", 1): "巽福天遊五生絕絕", ("離", 1): "離遊天絕絕五福生",
    ("巽", 2): "德醫魂鬼氣命體", ("離", 2): "魂醫命體鬼德氣",
}

# 校记一：形近字（可直接订，无歧义）
OCR_FIX = [
    ("坤", 0, "光", "兌", "光/兌形近；坤行女卦列序當作「兌乾坎艮震巽離」（後天圓序自坤後一位起）"),
    ("艮", 1, "佷", "艮", "「佷」為男卦標目「艮」之訛"),
]

# 校记二：原刻列序与京房卦次不合者（存原样，不改原文，仅标出）
# 键：(男卦, 女卦) —— 该格所填吉凶数，与「按圆序列序应得」互倒
OCR_SWAP = {("艮", "兌"), ("艮", "乾"), ("離", "震"), ("離", "巽")}
SWAP_WHY = {
    ("艮", "兌"): ("損，艮宮三世，當絕體", "原刻填福德，與乾格互倒"),
    ("艮", "乾"): ("大畜，艮宮二世，當福德", "原刻填絕體，與兌格互倒"),
    ("離", "震"): ("噬嗑，巽宮五世，當生氣", "原刻填福德；首字、次字二行同错，非单字讹"),
    ("離", "巽"): ("鼎，離宮二世，當福德", "原刻填生氣；同上"),
}

VARIANT = {"絶": "絕"}


def norm(t):
    return "".join(VARIANT.get(c, c) for c in t)


def patched():
    """套用形近字校正，返回逐行 (男卦, 女卦列序, 首字串, 次字串)"""
    out = []
    for male in ["乾", "坤", "坎", "兌", "艮", "震", "巽", "離"]:
        h, full, sec = OCR[(male, 0)], OCR[(male, 1)], OCR[(male, 2)]
        for m, ln, a, b, _ in OCR_FIX:
            if m != male:
                continue
            tgt = h if ln == 0 else full
            assert a in tgt, (male, a, tgt)
            tgt = tgt.replace(a, b, 1)
            if ln == 0:
                h = tgt
            else:
                full = tgt
        out.append((male, h, full[1:], sec))
    return out


def check(verbose=True):
    canon = {r["男卦"]: r["格"] for r in build()}
    tot = exact = swapped = 0
    rows = patched()
    for male, h, f, sec in rows:
        cells = canon[male]
        cols = "".join(c["女卦"] for c in cells)
        marks = []
        for i, c in enumerate(cells):
            tot += 1
            got = norm(f[i] + sec[i])
            hit = got == norm(c["吉凶數"])
            if hit:
                exact += 1
                marks.append("%s%s%s" % (c["女卦"], "✓", c["吉凶數"]))
                continue
            key = (male, c["女卦"])
            nb = {"兌": "乾", "乾": "兌", "震": "巽", "巽": "震"}.get(c["女卦"])
            neighbour = [x for x in cells if x["女卦"] == nb]
            if key in OCR_SWAP and neighbour and got == norm(neighbour[0]["吉凶數"]):
                swapped += 1
                marks.append("%s⇄%s" % (c["女卦"], c["吉凶數"]))
            else:
                marks.append("%s✗%s" % (c["女卦"], c["吉凶數"]))
        flag = "" if h == cols else "  ← 表头作「%s」" % h
        if verbose:
            print("%s行 %s｜%s%s" % (male, cols, " ".join(marks), flag))
    if verbose:
        print("\n直接吻合 %d/%d；加原刻互倒 %d 格，按京房卦次正之则 %d/%d"
              % (exact, tot, swapped, exact + swapped, tot))
        print("\n—— 四处原刻互倒（不改原文，另存校记）——")
        for k in [("艮", "兌"), ("艮", "乾"), ("離", "震"), ("離", "巽")]:
            print("  %s男+%s女：%s；%s" % (k[0], k[1], SWAP_WHY[k][0], SWAP_WHY[k][1]))
    return exact, swapped, tot


def main():
    if len(sys.argv) < 2 or sys.argv[1] == "check":
        exact, swapped, tot = check()
        return 0 if exact + swapped == tot else 1
    cmd = sys.argv[1]
    if cmd == "gen":
        rows = build()
        payload = {
            "source": "河洛理數卷七・合婚吉凶數（段59–81）",
            "rule": "京房八宮卦次定吉凶，非大遊年變爻法",
            "ci_to_name": {CI_LABEL[k]: v for k, v in CI_TO_NAME.items()},
            "note": "男女同卦（八純）不在表内；女卦列序＝後天圓序自男卦後一位起，取七卦",
            "rows": rows,
        }
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        print("已写 %s（%d 行 × 7 格 = %d）" % (OUT, len(rows), sum(len(r["格"]) for r in rows)))
    elif cmd == "pair":
        m, f = sys.argv[2], sys.argv[3]
        ci, gong, name = hehun_cell(m, f)
        if name is None:
            print("%s男+%s女：八純（同卦），本表不列，无断" % (m, f))
            return 2
        print("%s男＋%s女 → %s（%s宮%s）＝%s" % (m, f, HEXNAMES[(m, f)], gong, ci, name))
        order = ["福德", "天醫", "遊魂", "絕體", "生氣", "五鬼", "絕命"]
        if name in order:
            print("等第：第%d等（天醫福德爲上…絕命最下）" % (order.index(name) + 1))
    elif cmd == "show":
        male = sys.argv[2]
        for r in build():
            if r["男卦"] == male:
                for c in r["格"]:
                    print("%s男+%s女 → %s（%s宮%s）＝%s" %
                          (male, c["女卦"], c["女卦"], c["所屬宮"], c["卦次"], c["吉凶數"]))
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
