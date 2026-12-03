#!/usr/bin/env python3
"""实案回填结构校验（不产生、不编造任何应验数据）。

核对成长档案里的两类行：
  case     — 起盘快照。要能复算（zuo/yun/jian/ti_mode/cells）；要能计分还须
             claim（事前写下的断言）与 window（可核查窗口）。
  feedback — 事后回填。必须引用已存在的 case id；判定词限「符／偏／说不清」。

没有 claim/window 的 case 只算存档，不进命中率分母；没有 feedback 的 case
算「未验」。计分样本为 0 时如实报 0，不输出任何准确率。
"""
import io
import json
import os
import sys

VERDICTS = ("符", "偏", "说不清")
CORE = ("zuo", "yun", "jian", "ti_mode", "cells")
SCORE = ("claim", "window")


def read_rows(path):
    if not path or not os.path.exists(path):
        return []
    out = []
    with io.open(path, "r", encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as e:
                out.append({"_bad_line": ln, "_error": str(e)})
    return out


def main(argv=None, default_store=None):
    argv = list(argv or [])
    store = default_store
    if argv and argv[0].startswith("--dir"):
        store = argv[0].split("=", 1)[-1]
    rows = read_rows(store)
    cases = [r for r in rows if r.get("kind") == "case"]
    fbs = [r for r in rows if r.get("kind") == "feedback"]
    bad = [r for r in rows if "_bad_line" in r]
    ids = {str(r.get("id")) for r in cases}

    problems = []
    for r in bad:
        problems.append("第 %d 行 JSON 坏：%s" % (r["_bad_line"], r["_error"]))
    for r in cases:
        miss = [k for k in CORE if r.get(k) in (None, "", [], {})]
        if miss:
            problems.append("case %s 缺复算字段：%s" % (r.get("id", "?"), "、".join(miss)))
    for r in fbs:
        ref = str(r.get("ref") or r.get("case") or "")
        if not ref or ref not in ids:
            problems.append("feedback 引用不存在的 case：%s" % (ref or "空"))
        if r.get("verdict") not in VERDICTS:
            problems.append("feedback %s 判定词非法：%r（应为 %s）"
                            % (ref, r.get("verdict"), "/".join(VERDICTS)))
        if not r.get("date"):
            problems.append("feedback %s 缺回填日期" % ref)

    scoreable = [r for r in cases if all(r.get(k) not in (None, "") for k in SCORE)]
    scored_ids = {str(r.get("ref") or r.get("case")) for r in fbs
                  if r.get("verdict") in VERDICTS and r.get("date")}

    print("档案：%s" % (store or "（未找到）"))
    print("  case %d　feedback %d　坏行 %d" % (len(cases), len(fbs), len(bad)))
    print("  可复算 case %d　可计分 case %d　已回填 case %d"
          % (sum(1 for r in cases if all(r.get(k) not in (None, "", [], {}) for k in CORE)),
             len(scoreable), len(scored_ids & {str(r.get("id")) for r in scoreable})))
    n = len(scored_ids & {str(r.get("id")) for r in scoreable})
    if n == 0:
        print("  计分样本 0 —— 不产生应验率，也不把「未验」算成「不符」。")
    else:
        print("  计分样本 %d（仅统计，规则改不改由人定）" % n)
    for p in problems:
        print("  ✗ " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
