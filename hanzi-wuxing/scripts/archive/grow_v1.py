#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""汉字五行 · 成长档案（案例登记 / 采纳回填 / 统计 / 报告）

为什么需要这个
- 汉字五行没有客观标准，无法用对错校准
- 唯一有经验意义的校准是「你的实践最终采纳了哪一派、哪一派被推翻过」
- 所以记录的重点不是「算得对不对」，而是「判了什么、最后用了什么、后不后悔」

数据
- <技能目录>/grow/cases.jsonl，一行一案例，append-only，永不改写历史
- 回填也走 append（写新行 + 引用原 id），保留完整轨迹

用法
  python grow.py record --file case.json
  python grow.py record --stdin
  python grow.py list [--limit N]
  python grow.py show --id HX-20261024-001
  python grow.py feedback --id HX-20261024-001 --adopted 火 --result 采纳 --note "最终用了炎字"
  python grow.py stats
  python grow.py report [--out report.md]
  python grow.py export --out all.json
"""

import argparse
import datetime as _dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
DATA_DIR = os.path.join(SKILL_DIR, "grow")
DATA_FILE = os.path.join(DATA_DIR, "cases.jsonl")

RESULT_ENUM = ("采纳", "改判", "弃用", "未定", "存疑")

EXAMPLE = {
    "chars": ["阳"],
    "purpose": "补喜用",
    "verdicts": {"阳": "火"},
    "parties": {"阳": {"义": "火", "形": "土", "数": "土", "音": "歧"}},
    "adopted": "火",
    "result": "采纳",
    "note": "八字喜火，取阳字补之；形派归土不采，理由已在输出中说明",
}


def _init_io():
    for s in (sys.stdin, sys.stdout):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _now():
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _load():
    if not os.path.exists(DATA_FILE):
        return []
    out = []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return out


def _append(rec):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DATA_FILE, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _next_id(recs):
    today = _dt.date.today().strftime("%Y%m%d")
    prefix = f"HX-{today}-"
    n = sum(1 for r in recs if r.get("id", "").startswith(prefix))
    return f"{prefix}{n + 1:03d}"


def _effective(recs):
    """同 id 多行时，取最后一行（后写覆盖先写）"""
    cur = {}
    for r in recs:
        cur[r["id"]] = {**cur.get(r["id"], {}), **r}
    return sorted(cur.values(), key=lambda r: r.get("ts", ""))


# ---------------------------------------------------------------------------

def cmd_record(a):
    if a.file:
        with open(a.file, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = json.load(sys.stdin)
    if isinstance(data, list):
        recs = _load()
        ids = []
        for d in data:
            d.setdefault("ts", _now())
            d["id"] = _next_id(recs)
            _append(d)
            recs.append(d)
            ids.append(d["id"])
        print("已登记：" + "，".join(ids))
        return 0

    rec = dict(data)
    rec.setdefault("ts", _now())
    recs = _load()
    rec["id"] = _next_id(recs)
    _append(rec)
    print(f"已登记 {rec['id']}：{''.join(rec.get('chars', [])) or '(未填字)'} → {rec.get('adopted') or '未定'}")
    return 0


def cmd_list(a):
    recs = _effective(_load())
    if not recs:
        print("还没有案例。用 record 登记第一条。")
        return 0
    rows = recs[-a.limit:] if a.limit else recs
    print(f"{'ID':<18}{'字':<8}{'用途':<10}{'裁决':<8}{'采纳':<6}{'结果'}")
    print("-" * 62)
    for r in rows:
        verd = "／".join((r.get("verdicts") or {}).values()) or "—"
        print(f"{r.get('id',''):<18}{''.join(r.get('chars',[])):<8}"
              f"{r.get('purpose',''):<10}{verd:<8}"
              f"{r.get('adopted') or '—':<6}{r.get('result') or '未定'}")
    print(f"\n共 {len(recs)} 条")
    return 0


def cmd_show(a):
    recs = _effective(_load())
    hit = [r for r in recs if r.get("id") == a.id]
    if not hit:
        print(f"没有 {a.id}")
        return 1
    print(json.dumps(hit[0], ensure_ascii=False, indent=2))
    return 0


def cmd_feedback(a):
    recs = _effective(_load())
    hit = [r for r in recs if r.get("id") == a.id]
    if not hit:
        print(f"没有 {a.id}")
        return 1
    base = hit[0]
    upd = {"id": a.id, "ts": _now(), "feedback": True}
    if a.adopted:
        upd["adopted"] = a.adopted
    if a.result:
        if a.result not in RESULT_ENUM:
            print(f"result 只能是：{' / '.join(RESULT_ENUM)}")
            return 2
        upd["result"] = a.result
    if a.note:
        upd["note"] = (base.get("note", "") + "｜" + a.note).strip("｜")
    _append(upd)
    print(f"已回填 {a.id}：采纳={upd.get('adopted', base.get('adopted'))}，结果={upd.get('result', base.get('result'))}")
    return 0


def cmd_stats(a):
    recs = _effective(_load())
    if not recs:
        print("无数据。")
        return 0
    total = len(recs)
    done = [r for r in recs if r.get("result") in RESULT_ENUM and r.get("result") != "未定"]
    print(f"案例总数：{total}　已定论：{len(done)}")
    print()

    def dist(key, label):
        c = {}
        for r in recs:
            v = r.get(key) or "未填"
            c[v] = c.get(v, 0) + 1
        print(f"【{label}】")
        for k, v in sorted(c.items(), key=lambda x: -x[1]):
            print(f"  {k:<10}{v:>3}　{'▇' * v}")
        print()

    dist("purpose", "用途分布")
    dist("result", "结果分布")

    print("【裁决方向】")
    c = {}
    for r in recs:
        for ch, v in (r.get("verdicts") or {}).items():
            c[v] = c.get(v, 0) + 1
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        print(f"  {k:<10}{v:>3}　{'▇' * v}")
    print()

    print("【改判率】")
    if done:
        changed = sum(1 for r in done if r.get("result") == "改判")
        print(f"  改判 {changed} / 定论 {len(done)} = {changed / len(done):.0%}")
        if changed / len(done) > 0.3:
            print("  → 偏高。多半是「义主形辅」这条裁决和你的实际用法不合，考虑调整口径。")
    else:
        print("  还没有定论案例。")
    return 0


def cmd_report(a):
    recs = _effective(_load())
    lines = ["# 汉字五行 · 成长报告", "", f"生成时间：{_now()}　案例数：{len(recs)}", ""]
    if not recs:
        lines.append("暂无案例。")
    else:
        lines += ["## 案例明细", "", "| ID | 字 | 用途 | 裁决 | 采纳 | 结果 | 备注 |",
                  "|---|---|---|---|---|---|---|"]
        for r in recs:
            verd = "／".join((r.get("verdicts") or {}).values()) or "—"
            lines.append(f"| {r.get('id','')} | {''.join(r.get('chars',[]))} | "
                         f"{r.get('purpose','')} | {verd} | "
                         f"{r.get('adopted') or '—'} | {r.get('result') or '未定'} | "
                         f"{(r.get('note') or '').replace('|','／')} |")
        lines += ["", "## 说明", "",
                  "汉字五行无客观标准，本报告不做「准确率」统计——那需要客观真值，而这里没有。",
                  "有意义的只有两项：**改判率**（你的实操与「义主形辅」口径的偏离程度）和**用途分布**（你在什么场景下真的需要这套东西）。"]
    text = "\n".join(lines) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"已写入 {a.out}")
    else:
        print(text)
    return 0


def cmd_export(a):
    recs = _effective(_load())
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(recs, f, ensure_ascii=False, indent=2)
    print(f"已导出 {len(recs)} 条到 {a.out}")
    return 0


def main(argv=None):
    _init_io()
    ap = argparse.ArgumentParser(description="汉字五行技能 · 成长档案")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("record", help="登记案例")
    p.add_argument("--file", help="JSON 文件")
    p.add_argument("--stdin", action="store_true", help="从 stdin 读 JSON")
    p.add_argument("--example", action="store_true", help="打印示例 JSON")
    p.set_defaults(func=cmd_record)

    p = sub.add_parser("list", help="列出案例")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="看单条")
    p.add_argument("--id", required=True)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("feedback", help="回填采纳与结果")
    p.add_argument("--id", required=True)
    p.add_argument("--adopted", help="实际采纳的五行")
    p.add_argument("--result", help=" / ".join(RESULT_ENUM))
    p.add_argument("--note", help="补充说明")
    p.set_defaults(func=cmd_feedback)

    p = sub.add_parser("stats", help="统计")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("report", help="出报告")
    p.add_argument("--out", help="输出 md 路径")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("export", help="导出 JSON")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_export)

    a = ap.parse_args(argv)
    if not getattr(a, "func", None):
        if getattr(a, "example", False):
            print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))
            return 0
        ap.print_help()
        return 0
    if a.cmd == "record" and getattr(a, "example", False):
        print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))
        return 0
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
