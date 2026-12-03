# -*- coding: utf-8 -*-
"""卷六五部参评格表：已录格条的管理与校验。

数据 data/juan6_ge.jsonl，一格一行：
  部 / 码 / 男 / 女 / 岁（各二句）/ 页 / 注

用法:
  python ge.py check            统计与步长校验
  python ge.py show 水 2534     查一格
  python ge.py md               输出 markdown 对照表
  python ge.py gaps             列出码序断点
"""
import io, json, os, sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "..", "data", "juan6_ge.jsonl")
BU = ["水", "火", "木", "金", "土"]


_MISSING = """本包不含卷六 388 格诗断。

该数据系据现代排印整理本逐格录入，含整理者权利，为避版权问题
未随包分发。本包只提供格的编码规则、查法与断法框架。

自备原书后按下列格式建 data/juan6_ge.jsonl（一格一行）：
  {"部":"水","码":"2330","男":["句一","句二"],"女":["句一","句二"],
   "岁":["句一","句二"],"页":512,"注":""}
部为 水／火／木／金／土，码为四位数字串。建好后本命令即恢复。
"""


def load():
    rows = []
    if not os.path.exists(PATH):
        sys.stderr.write(_MISSING)
        raise SystemExit(2)
    with io.open(PATH, encoding="utf-8") as f:
        for i, ln in enumerate(f, 1):
            ln = ln.strip()
            if not ln:
                continue
            d = json.loads(ln)
            d["_line"] = i
            rows.append(d)
    return rows


def num(code):
    """格码转整数；含「？」或非四位者返回 None"""
    if not code or "？" in code or "?" in code or len(code) != 4:
        return None
    if code.isdigit():                     # 现库内一律存阿拉伯数字串
        return int(code)
    d = "〇零一二三四五六七八九"            # 兼容汉字码
    try:
        return int("".join(str(d.index(c)) for c in code))
    except ValueError:
        return None


def stats(rows):
    by = OrderedDict((b, []) for b in BU)
    for r in rows:
        by.setdefault(r["部"], []).append(r)
    print("格条合计 %d" % len(rows))
    for b, v in by.items():
        if not v:
            continue
        pages = sorted({str(r["页"]) for r in v})
        nums = [num(r["码"]) for r in v]
        nums = [x for x in nums if x is not None]
        print("  %s部 %2d 格  页 %s  码 %s..%s" %
              (b, len(v), ",".join(str(p) for p in pages),
               v[0]["码"], v[-1]["码"]))
    # 缺句统计
    holes = [r for r in rows if not all(r[k][1] for k in ("男", "女", "岁"))]
    print("  句缺 %d 格：%s" % (len(holes), "、".join(r["码"] for r in holes)))


def gaps(rows):
    """同部内按录入顺序，相邻两码的差；非 +101 者列出"""
    by = OrderedDict()
    for r in rows:
        by.setdefault(r["部"], []).append(r)
    for b, v in by.items():
        print("== %s部 ==" % b)
        prev = None
        for r in v:
            cur = num(r["码"])
            tag = ""
            if prev is not None and cur is not None:
                d = cur - prev[1]
                if d == 101:
                    tag = "  +101 ✓"
                elif d == 1:
                    tag = "  +1"
                else:
                    tag = "  %+d  ← 断" % d
            print("  %s%s" % (r["码"], tag))
            if cur is not None:
                prev = (r["码"], cur)
    print("\n判读：格码不是一条递增数列，而是「块 + 块标」。块内多 +101（首二位与后二位同步进一），"
          "每块以 33xx 收尾，下一块首＝该标 −1099。用 block() 验。")


def block(rows, bu="水"):
    """按「33xx 收尾」切块，验 −1099 规则，并报重码"""
    v = [r for r in rows if r["部"] == bu and num(r["码"]) is not None]
    blocks, cur = [], []
    for r in v:
        cur.append(r)
        if 3300 <= num(r["码"]) < 3400:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    print("== %s部 分块（%d 块）==" % (bu, len(blocks)))
    ok = tot = 0
    for i, b in enumerate(blocks):
        head, last = b[0]["码"], b[-1]["码"]
        nxt = blocks[i + 1][0]["码"] if i + 1 < len(blocks) else "—"
        d = (num(nxt) - num(last)) if nxt != "—" else None
        flag = "" if d is None else ("  ✓ −1099" if d == -1099 else "  ✗ %+d" % d)
        if d is not None:
            tot += 1
            ok += d == -1099
        print("  %s 起 %-5s … 标 %-5s 共%2d格 → 下块 %-5s%s"
              % ("块%2d" % (i + 1), head, last, len(b), nxt, flag))
    print("  −1099 规则 %d/%d" % (ok, tot))
    from collections import Counter
    c = Counter(r["码"] for r in v)
    dup = {k: n for k, n in c.items() if n > 1}
    print("  重码：%s" % (("、".join("%s×%d" % (k, n) for k, n in dup.items())) if dup else "无"))


ZHI = "子丑寅卯辰巳午未申酉戌亥"


def span(a, b):
    """a 顺数至 b 的字数，含首尾；同支作 13（与 canjian.py 同法）"""
    d = (ZHI.index(b) - ZHI.index(a)) % 12
    return 12 + 1 if d == 0 else d + 1


def dayun(rows, base, yun, day, bu=None):
    """大运取数：起数 + 从运支顺数至日支之位数（含首尾，直接相加，不乘百）。

    查格限本部：部由年纳音定（起数时已定），跨部同码另有其格，不可混取。"""
    n = span(yun, day)
    code = int(base) + n
    print("起数 %s ＋ 运支%s→日支%s 共%d数 ＝ %d" % (base, yun, day, n, code))
    if bu is None:
        b0 = [r for r in rows if r["码"] == str(base)]
        bu = b0[0]["部"] if b0 else None
    if bu:
        print("  本部：%s" % bu)
    hit = [r for r in rows if r["码"] == str(code) and (bu is None or r["部"] == bu)]
    if not hit:
        print("  → %s部无 %d 之格" % (bu or "?", code))
        # 诊断：本部邻格、别部同码、格数读法（后者非原书口径，仅备一说）
        if bu:
            bk = sorted((r for r in rows if r["部"] == bu), key=lambda r: int(r["码"]))
            lo = [r for r in bk if int(r["码"]) < code]
            hi = [r for r in bk if int(r["码"]) > code]
            if lo:
                print("     前一格 %s（p%s）：%s" % (lo[-1]["码"], lo[-1]["页"], lo[-1]["男"][0]))
            if hi:
                print("     后一格 %s（p%s）：%s" % (hi[0]["码"], hi[0]["页"], hi[0]["男"][0]))
            idx = [i for i, r in enumerate(bk) if int(r["码"]) == int(base)]
            if idx and idx[0] + n < len(bk):
                g = bk[idx[0] + n]
                print("     若按「格数」走 %d 格（非原书口径，原例 2542＋6＝2548 系码值相加）"
                      "则落 %s：%s" % (n, g["码"], g["男"][0]))
        other = [r for r in rows if r["码"] == str(code)]
        if other:
            print("     别部同码：%s"
                  % "、".join("%s部 %s「%s」"
                              % (r["部"], ("p" + str(r["页"])) if not str(r["页"]).upper().startswith("P")
                                 else str(r["页"]), r["男"][0]) for r in other))
        return None
    r = hit[0]
    print("  → %s部 %s（页%s）" % (r["部"], r["码"], r["页"]))
    for k, lab in (("男", "男命"), ("女", "女命"), ("岁", "岁运")):
        print("     %s：%s" % (lab, "／".join(r[k])))
    return r


def show(bu, code):
    for r in load():
        if r["部"] == bu and r["码"] == code:
            print("%s部 %s（第 %s 页）" % (r["部"], r["码"], r["页"]))
            for k, name in (("男", "男命"), ("女", "女命"), ("岁", "岁运")):
                print("  %s：%s／%s" % (name, r[k][0] or "□", r[k][1] or "□"))
            if r["注"]:
                print("  注：%s" % r["注"])
            return 0
    print("未录：%s部 %s" % (bu, code))
    return 1


def md(rows):
    print("| 部 | 格码 | 男命（竖看） | 女命（竖看） | 岁运（竖看） | 页 |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        cell = lambda a: "／".join(x for x in a if x) or "□"
        print("| %s | %s | %s | %s | %s | %d |" %
              (r["部"], r["码"], cell(r["男"]), cell(r["女"]), cell(r["岁"]), r["页"]))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    rows = load()
    if cmd == "check":
        stats(rows)
        print()
        gaps(rows)
    elif cmd == "show":
        return show(sys.argv[2], sys.argv[3])
    elif cmd == "md":
        md(rows)
    elif cmd == "block":
        block(load(), sys.argv[2] if len(sys.argv) > 2 else "水")
    elif cmd == "dayun":
        # python scripts/ge.py dayun 2542 巳 戌   → 2548
        dayun(load(), sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "gaps":
        gaps(rows)
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
