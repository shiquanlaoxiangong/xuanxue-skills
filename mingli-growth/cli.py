# -*- coding: utf-8 -*-
"""mingli-growth 命令行。退出码：0 正常 ｜ 2 输入非法 ｜ 4 体检发现 invalid"""

import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from growth import engine as E  # noqa: E402


def cmd_record(a):
    row = json.loads(a.data) if a.data else {}
    if a.data:
        row.setdefault("pkg", a.pkg or "")
    for k in ("claim", "domain", "window", "basis", "note", "target_year", "subject",
              "sizhu", "question", "duan", "yingshi"):
        v = getattr(a, k, None)
        if v not in (None, ""):
            row[k] = v
    if a.pkg and not row.get("pkg"):
        row["pkg"] = a.pkg
    r = E.append(a.store, row, a.profile or None)
    print(json.dumps({k: v for k, v in r.items() if not k.startswith("_")}, ensure_ascii=False))
    return 0


def cmd_feedback(a):
    r = E.add_feedback(a.store, a.id, a.verdict, a.note or "", a.date or None)
    print(json.dumps({k: v for k, v in r.items()}, ensure_ascii=False))
    return 0


def cmd_list(a):
    rows, _ = E.read_store(a.store)
    eff = E.effective(rows)
    rows = [r for r in rows if r.get("kind") != "feedback"]
    if a.pkg:
        rows = [r for r in rows if r.get("pkg") == a.pkg]
    if a.verdict:
        rows = [r for r in rows if eff.get(r.get("id")) == a.verdict]
    if a.domain:
        rows = [r for r in rows if r.get("domain") == a.domain]
    for r in rows[: a.limit]:
        print("%-22s %-14s %-8s %-6s %s" % (
            r.get("id"), r.get("pkg", "")[:14], r.get("domain", ""),
            eff.get(r.get("id"), "?"), (r.get("claim") or r.get("duan") or "")[:40]))
    print("—— 共 %d 条" % len(rows))
    return 0


def cmd_show(a):
    rows, _ = E.read_store(a.store)
    eff = E.effective(rows)
    hit = [r for r in rows if r.get("id") == a.id]
    if not hit:
        sys.stderr.write("找不到 %s\n" % a.id)
        return 2
    for r in hit:
        print(json.dumps({k: v for k, v in r.items() if not k.startswith("_")},
                         ensure_ascii=False, indent=1))
    fbs = [r for r in rows if r.get("kind") == "feedback" and r.get("ref") == a.id]
    print("\n当前判读：%s（feedback %d 条）" % (eff.get(a.id, "未验"), len(fbs)))
    return 0


def cmd_stats(a):
    rows, _ = E.read_store(a.store)
    st = E.stats(rows)
    print("%-24s %-10s %4s %4s %4s %6s %6s %s" % (
        "包", "领域", "应", "半", "不应", "未验", "计分", "命中率"))
    for s in st:
        print("%-24s %-10s %4d %4d %4d %6d %6d %s" % (
            s["pkg"][:24], s["domain"][:10], s["hit"], s["partial"], s["miss"],
            s["pending"], s["scored"], "-" if s["rate"] is None else "%.1f%%" % (s["rate"] * 100)))
    tot = {"hit": sum(s["hit"] for s in st), "partial": sum(s["partial"] for s in st),
           "miss": sum(s["miss"] for s in st), "pending": sum(s["pending"] for s in st)}
    den = tot["hit"] + tot["partial"] + tot["miss"]
    print("合计：应 %d 半 %d 不应 %d 未验 %d ｜ 计分 %d ｜ 命中率 %s" % (
        tot["hit"], tot["partial"], tot["miss"], tot["pending"], den,
        "-" if not den else "%.1f%%" % ((tot["hit"] + 0.5 * tot["partial"]) / den * 100)))
    return 0


def cmd_report(a):
    rows, issues = E.check_store(a.store)
    st = E.stats(rows)
    md = ["# 成长档案报告", "", "- 库：`%s`" % E.store_path(a.store),
          "- 条数：%d（其中反馈行 %d）" % (len(rows), sum(1 for r in rows if r.get("kind") == "feedback")),
          "- 生成：%s" % E._now(), "", "## 命中率", "",
          "| 包 | 领域 | 应验 | 部分 | 不应验 | 未验 | 命中率 |", "|---|---|---|---|---|---|---|"]
    for s in st:
        md.append("| %s | %s | %d | %d | %d | %d | %s |" % (
            s["pkg"], s["domain"], s["hit"], s["partial"], s["miss"], s["pending"],
            "-" if s["rate"] is None else "%.1f%%" % (s["rate"] * 100)))
    inv = [i for i in issues if i["level"] == "invalid"]
    md += ["", "## 体检", "", "- invalid：%d ｜ warn：%d" % (len(inv), len(issues) - len(inv))]
    for i in inv[:30]:
        md.append("- `%s` 第 %s 行 %s：%s" % (i.get("id"), i.get("line"), i["code"], i.get("msg", "")))
    out = a.out or os.path.join(a.store, "成长报告.md")
    with io.open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("已写：%s" % out)
    return 0


def cmd_check(a):
    targets = [a.store] if a.store else []
    if a.all:
        targets += E.discover_stores(a.root)
    if not targets:
        sys.stderr.write("给 --store 或 --all\n")
        return 2
    tot_inv = tot_warn = 0
    for t in targets:
        rows, issues = E.check_store(t)
        inv = [i for i in issues if i["level"] == "invalid"]
        warn = [i for i in issues if i["level"] == "warn"]
        tot_inv += len(inv)
        tot_warn += len(warn)
        flag = "OK  " if not inv else "FAIL"
        print("%s %-58s 行 %3d ｜ invalid %2d ｜ warn %2d" % (
            flag, os.path.basename(os.path.dirname(os.path.dirname(t))) or t, len(rows),
            len(inv), len(warn)))
        for i in (inv + warn)[: a.show]:
            print("      L%-4s %-14s %s" % (i.get("line"), i["code"], i.get("msg", "")[:80]))
    print("\n合计：invalid %d ｜ warn %d ｜ 库 %d" % (tot_inv, tot_warn, len(targets)))
    return 4 if tot_inv else 0


def cmd_export(a):
    rows, _ = E.read_store(a.store)
    eff = E.effective(rows)
    out = [{k: v for k, v in r.items() if not k.startswith("_")} | {"current_verdict": eff.get(r.get("id"))}
           for r in rows]
    with io.open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("已写：%s（%d 条）" % (a.out, len(out)))
    return 0


def cmd_profiles(a):
    for k, v in E.PROFILES.items():
        print("%-12s %s\n             附加字段：%s" % (k, v["desc"], ", ".join(v["fields"]) or "—"))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="mingli-growth", description="成长档案引擎")
    s = ap.add_subparsers(dest="cmd", required=True)

    p = s.add_parser("record", help="追加一条记录")
    p.add_argument("--store", required=True)
    p.add_argument("--pkg", default="")
    p.add_argument("--profile", choices=list(E.PROFILES))
    p.add_argument("--data", help="整条 JSON（其余 --flag 会覆盖同名键）")
    for k in ("claim", "domain", "window", "basis", "note", "subject", "sizhu", "question", "duan", "yingshi"):
        p.add_argument("--" + k, default=None)
    p.add_argument("--target-year", dest="target_year", type=int, default=None)
    p.set_defaults(func=cmd_record)

    p = s.add_parser("feedback", help="追加判读（不改原行）")
    p.add_argument("--store", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--verdict", required=True,
                   choices=list(E.VERDICT) + list(E._VERDICT_IN))
    p.add_argument("--note", default="")
    p.add_argument("--date", default="")
    p.set_defaults(func=cmd_feedback)

    p = s.add_parser("list", help="列出记录")
    p.add_argument("--store", required=True)
    p.add_argument("--pkg"); p.add_argument("--domain")
    p.add_argument("--verdict", choices=list(E.VERDICT))
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_list)

    p = s.add_parser("show", help="看单条及其反馈")
    p.add_argument("--store", required=True); p.add_argument("--id", required=True)
    p.set_defaults(func=cmd_show)

    p = s.add_parser("stats", help="分领域命中率")
    p.add_argument("--store", required=True)
    p.set_defaults(func=cmd_stats)

    p = s.add_parser("report", help="生成 markdown 报告")
    p.add_argument("--store", required=True); p.add_argument("--out", default="")
    p.set_defaults(func=cmd_report)

    p = s.add_parser("check", help="体检（可按纪律判 invalid）")
    p.add_argument("--store", default=""); p.add_argument("--all", action="store_true")
    p.add_argument("--root", default=""); p.add_argument("--show", type=int, default=3)
    p.set_defaults(func=cmd_check)

    p = s.add_parser("export", help="导出 JSON")
    p.add_argument("--store", required=True); p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_export)

    p = s.add_parser("profiles", help="列出档案模板")
    p.set_defaults(func=cmd_profiles)

    a = ap.parse_args()
    try:
        return a.func(a) or 0
    except ValueError as e:
        sys.stderr.write("拒绝：%s\n" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
