# -*- coding: utf-8 -*-
"""mingli-growth · 统一外壳

各技能包的 `scripts/grow.py` 只剩两句：取命名空间、调 `main()`。
所有通用子命令（record/feedback/list/show/stats/report/export/check/path/selftest）
都实现在这里，包内不再各写一套。

包的专业逻辑（要复算盘面、要分节统计）走 `ext` 钩子，不进引擎：
    build(opts, ctx)          -> dict      造一条记录（可复算盘面）
    stats_extra(rows, ctx)    -> list|None 专业统计附加段
    report_extra(rows, ctx)   -> list|None 报告附加段
    subcommands()             -> dict      {子命令名: 处理函数}

透传：record/feedback 里任何未识别的 `--键 值` 都会进记录（键的 `-` 转 `_`），
同一个键出现两次收成列表——各包原有参数不需要在这里逐一登记。
"""

import argparse
import importlib.util
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from growth import engine as E          # noqa: E402
from growth import namespaces as NS     # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


# ------------------------------------------------------------------ 小工具
def _load_ext(ns):
    path = ns.get("ext_abs")
    if not path or not os.path.exists(path):
        return None
    spec = importlib.util.spec_from_file_location("grow_ext_" + ns["ns"].replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _scan(tokens):
    """把 --键 值 扫成 {键: 值或[值...]}。认 --k=v、--k v、--flag。"""
    out, i = {}, 0
    while i < len(tokens):
        t = tokens[i]
        if not t.startswith("--"):
            i += 1
            continue
        key = t[2:].replace("-", "_")
        if "=" in key:
            key, val = key.split("=", 1)
            val = [val]
            i += 1
        elif i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
            val = [tokens[i + 1]]
            i += 2
        else:
            val = [True]
            i += 1
        if key in out:
            out[key] = (out[key] if isinstance(out[key], list) else [out[key]]) + val
        else:
            out[key] = val[0] if len(val) == 1 else val
    return out


def _list_of(v):
    if v in (None, ""):
        return []
    return v if isinstance(v, list) else [v]


def _pick(kv, *names):
    for n in names:
        if kv.get(n) not in (None, "", True, False):
            return kv[n]
    return None


def _read_rows(ns, opts):
    """按 --group / --store 读一个或多个库，返回 (rows, errs, files)。"""
    if opts.get("store"):
        target = opts["store"]
        return (*E.read_store(target, ns), [E.store_path(target)])
    if opts.get("group") or ns.get("group") != ns["ns"]:
        # 同组各包互相看得见（梅花六件套是一个整体台账）
        files, rows, errs = [], [], []
        for st in NS.stores_in_group(ns["group"]):
            fp = E.store_path(st)
            if not os.path.exists(fp):
                continue
            r, e = E.read_store(st, ns)
            rows += r
            errs += e
            files.append(fp)
        return rows, errs, files
    return (*E.read_store(ns["store_abs"], ns), [E.store_path(ns["store_abs"])])


def _rows_of(ns, store_abs):
    return E.read_store(store_abs, ns)


# ------------------------------------------------------------------ 子命令
def cmd_record(ns, kv, ext):
    row = {}
    if kv.get("data"):
        row = json.loads(kv["data"]) if isinstance(kv["data"], str) else dict(kv["data"])
    batch = None
    if kv.get("file"):
        with io.open(kv["file"], "r", encoding="utf-8") as f:
            got = json.load(f)
        if isinstance(got, list):
            batch = got
        elif isinstance(got, dict):
            row = got
    if kv.get("stdin"):
        got = json.loads(sys.stdin.read())
        if isinstance(got, list):
            batch = got
        elif isinstance(got, dict):
            row = got

    skip = {"data", "file", "stdin", "store", "group", "json", "quiet"}
    passthru = {k: v for k, v in kv.items() if k not in skip}

    store = kv.get("store") or ns["store_abs"]
    ctx = {"ns": ns, "store": store, "rows": _rows_of(ns, store)[0]}

    if ext is not None and hasattr(ext, "build"):
        built = ext.build(passthru, ctx)
        if built is not None:
            row = {**row, **built}

    for k, v in passthru.items():
        if k in ("id", "domain", "claim", "duan", "window", "basis", "note", "target_year",
                 "subject", "sizhu", "question", "yingshi", "item", "ge", "topic", "char",
                 "entry", "result", "adopted", "method", "confidence", "tags", "level",
                 "preset", "birth", "time", "lon", "sex", "name", "place", "pillars"):
            if k not in row and v not in (None, "", True):
                row[k] = v
    for k in ("item", "tags"):
        if isinstance(row.get(k), list) and len(row[k]) == 1:
            row[k] = row[k][0]

    if not row.get("domain"):
        row["domain"] = _pick(passthru, "domain", "topic", "section", "item", "ge") or ""
    row.pop("preset", None)
    if batch is not None:                     # 一次登记多条（汉字五行支持批量）
        ids = [E.append(store, dict(x), ns=ns)["id"] for x in batch if isinstance(x, dict)]
        print(json.dumps({"ok": True, "ids": ids, "store": E.store_path(store)},
                         ensure_ascii=False))
        return 0
    r = E.append(store, row, ns=ns)
    print(json.dumps({"ok": True, "id": r["id"], "pkg": r.get("pkg"),
                      "store": E.store_path(store)}, ensure_ascii=False))
    return 0


def cmd_feedback(ns, kv, ext):
    rid = kv.get("id")
    if not rid:
        raise ValueError("feedback 需给 --id")
    v = _pick(kv, "verdict", "result")
    if v is None:
        raise ValueError("feedback 需给 --verdict 或 --result")
    store = kv.get("store") or ns["store_abs"]
    # 其余 --键 一律并进反馈行（如 --adopted 木：采纳值本身不是判定）
    extras = {k: val for k, val in kv.items() if k not in
              ("id", "verdict", "result", "note", "date", "store", "group")}
    r = E.add_feedback(store, rid, v, kv.get("note") or "", kv.get("date") or "",
                       ns=ns, extras=extras)
    print(json.dumps({"ok": True, "id": rid, "verdict": r["verdict"],
                      "fb": r["id"]}, ensure_ascii=False))
    return 0


def cmd_list(ns, kv, ext):
    rows, _, _ = _read_rows(ns, kv)
    eff = E.effective(rows, ns.get("verdict_map"))
    rows = [r for r in rows if r.get("kind") != "feedback"]
    for f, keys in (("pkg", ("pkg", "skill")), ("domain", ("domain", "topic", "section")),
                    ("verdict", ("verdict",))):
        want = kv.get(f) or (kv.get("skill") if f == "pkg" else None)
        if want:
            rows = [r for r in rows if any(str(r.get(k, "")) == str(want) for k in keys)
                    or (f == "verdict" and eff.get(r.get("id")) == want)]
    limit = int(kv.get("limit") or 30)
    rows = rows[-limit:] if limit else rows
    for r in rows:
        print("%-26s %-16s %-10s %-6s %s" % (
            str(r.get("id"))[:26], str(r.get("pkg") or r.get("skill") or "")[:16],
            str(r.get("domain") or r.get("topic") or r.get("section") or "")[:10],
            eff.get(r.get("id"), "?"),
            str(r.get("claim") or r.get("duan") or r.get("note") or "")[:40]))
    print("—— 共 %d 条" % len(rows))
    return 0


def cmd_show(ns, kv, ext):
    rows, _, _ = _read_rows(ns, kv)
    rid = kv.get("id")
    hit = [r for r in rows if str(r.get("id")) == str(rid)]
    if not hit:
        sys.stderr.write("找不到 %s\n" % rid)
        return 2
    eff = E.effective(rows, ns.get("verdict_map"))
    for r in hit:
        print(json.dumps({k: v for k, v in r.items() if not k.startswith("_")},
                         ensure_ascii=False, indent=1))
    fbs = [r for r in rows if r.get("kind") == "feedback"
           and (r.get("ref") or r.get("case")) == rid]
    print("\n当前判读：%s（%s｜feedback %d 条）" % (
        E.VERDICT.get(eff.get(rid), "未验"), rid, len(fbs)))
    for f in fbs:
        print("  - %s %s %s" % (f.get("verdict_on", ""), f.get("verdict"), f.get("note", "")))
    return 0


def cmd_stats(ns, kv, ext):
    rows, _, files = _read_rows(ns, kv)
    by = kv.get("by") or ("result" if ns.get("raw_verdict") else E.default_by(rows))
    vmap = ns.get("verdict_map")
    print("分组：%s ｜ 库 %d 个 ｜ 原有行 %d" % (by, len(files), len(rows)))
    if ns.get("raw_verdict"):
        # 文献裁决类：只出分布，不算应验率
        by2 = kv.get("by")
        if by2:
            rs = E.raw_stats(rows, by=by2)
            print("%-24s %-14s %-8s %s" % ("包", by2, "条数", "分布"))
            for s in rs:
                print("%-24s %-14s %-8d %s" % (s["pkg"][:24], str(s["domain"])[:14], s["n"],
                                               " ".join("%s %d" % kv2 for kv2 in sorted(s["counts"].items()))))
        else:
            tot = {}
            for r in rows:
                if r.get("kind") == "feedback":
                    continue
                v = r.get("result")
                if v in (None, ""):
                    fb = r.get("feedback")
                    v = (fb or {}).get("result") if isinstance(fb, dict) else None
                tot[str(v or "-")] = tot.get(str(v or "-"), 0) + 1
            print("原词分布（不折算应验率）：")
            for w, n in sorted(tot.items(), key=lambda x: -x[1]):
                print("  %-10s %d" % (w, n))
            print("  共 %d 条 ｜ 要看交叉表加 --by entry" % sum(tot.values()))
        return 0
    ufn = getattr(ext, "units", None) if ext is not None else None
    st = E.stats(rows, by=by, vmap=vmap, exclude_items=ns.get("exclude_items") or (),
                 unit_fn=ufn)
    print("%-24s %-14s %4s %4s %4s %6s %6s %s" % (
        "包", by[:14], "应", "半", "不应", "未验", "计分", "命中率"))
    for s in st:
        print("%-24s %-14s %4d %4d %4d %6d %6d %s" % (
            s["pkg"][:24], str(s["domain"])[:14], s["hit"], s["partial"], s["miss"],
            s["pending"], s["scored"],
            "-" if s["rate"] is None else "%.1f%%" % (s["rate"] * 100)))
    tot = {k: sum(s[k] for s in st) for k in ("hit", "partial", "miss", "pending", "void")}
    den = tot["hit"] + tot["partial"] + tot["miss"]
    print("合计：应 %d 半 %d 不应 %d 未验 %d 作废 %d ｜ 计分 %d ｜ 命中率 %s" % (
        tot["hit"], tot["partial"], tot["miss"], tot["pending"], tot["void"], den,
        "-" if not den else "%.1f%%" % ((tot["hit"] + 0.5 * tot["partial"]) / den * 100)))
    if ext is not None and hasattr(ext, "stats_extra"):
        extra = ext.stats_extra(rows, {"ns": ns, "eff": E.effective(rows, vmap)})
        if extra:
            print()
            print("\n".join(extra))
    return 0


def cmd_report(ns, kv, ext):
    rows, issues, files = _read_rows(ns, kv)
    by = kv.get("by") or E.default_by(rows)
    vmap = ns.get("verdict_map")
    ufn = getattr(ext, "units", None) if ext is not None else None
    st = E.stats(rows, by=by, vmap=vmap, exclude_items=ns.get("exclude_items") or (),
                 unit_fn=ufn)
    eff = E.effective(rows, vmap)
    md = ["# %s · 成长报告" % ns.get("label", ns["ns"]), "",
          "- 包：`%s`" % ns["ns"],
          "- 库：%s" % "、".join("`%s`" % f for f in files),
          "- 条数：%d（反馈行 %d）" % (len(rows), sum(1 for r in rows if r.get("kind") == "feedback")),
          "- 分组：%s" % by,
          "- 生成：%s" % E._now(), ""]
    # naming-case：取名没有到期日，「命中率」是错位的说法，改按名主实际处置表述
    if ns.get("profile") == "naming-case":
        md += ["## 名主处置", "",
               "> 取名不判应验。此表记的是名主／家长最终怎么处置这个名字："
               "沿用＝落笔上了户口，将就＝用但有瑕疵，改名＝已弃用。", "",
               "| 包 | %s | 沿用 | 将就 | 改名 | 未报 | 沿用率 |" % by,
               "|---|---|---|---|---|---|---|"]
        for s in st:
            md.append("| %s | %s | %d | %d | %d | %d | %s |" % (
                s["pkg"], s["domain"], s["hit"], s["partial"], s["miss"], s["pending"],
                "-" if s["rate"] is None else "%.0f%%" % (s["rate"] * 100)))
    else:
        md += ["## 命中率", "",
               "| 包 | %s | 应验 | 部分 | 不应验 | 未验 | 命中率 |" % by,
               "|---|---|---|---|---|---|---|"]
        for s in st:
            md.append("| %s | %s | %d | %d | %d | %d | %s |" % (
                s["pkg"], s["domain"], s["hit"], s["partial"], s["miss"], s["pending"],
                "-" if s["rate"] is None else "%.1f%%" % (s["rate"] * 100)))
    bad = [r for r in rows if r.get("kind") != "feedback" and eff.get(r.get("id")) == "miss"]
    md += ["", "## 不应验（复盘用）" if ns.get("profile") != "naming-case"
           else "## 已改名／被读错（复盘用）", ""]
    md += ["- **%s**｜%s｜%s" % (r.get("id"), r.get("pkg", ""),
                                str(r.get("claim") or r.get("duan") or r.get("chosen")
                                    or r.get("name") or "")[:80]) for r in bad] or ["（无）"]
    pend = [r for r in rows if r.get("kind") != "feedback" and eff.get(r.get("id")) == "pending"]
    md += ["", "## 未验", ""]
    md += ["- %s｜%s" % (r.get("id"), str(r.get("claim") or r.get("duan")
                                        or r.get("chosen") or r.get("name") or "")[:60])
           for r in pend[:30]] or ["（无）"]
    inv = [i for i in issues if i["level"] == "invalid"]
    md += ["", "## 体检", "", "- invalid：%d ｜ warn：%d" % (len(inv), len(issues) - len(inv))]
    for i in inv[:30]:
        md.append("- `%s` 第 %s 行 %s：%s" % (i.get("id"), i.get("line"), i["code"], i.get("msg", "")))
    if ext is not None and hasattr(ext, "report_extra"):
        extra = ext.report_extra(rows, {"ns": ns, "eff": eff})
        if extra:
            md += extra
    text = "\n".join(md) + "\n"
    out = kv.get("out")
    if out:
        with io.open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print("已写：%s" % out)
    else:
        print(text)
    return 0


def cmd_export(ns, kv, ext):
    rows, _, _ = _read_rows(ns, kv)
    eff = E.effective(rows, ns.get("verdict_map"))
    out = kv.get("out") or (ns["ns"] + "-cases.json")
    data = [{k: v for k, v in r.items() if not k.startswith("_")} |
            {"current_verdict": eff.get(r.get("id"))} for r in rows]
    with io.open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("已写：%s（%d 条）" % (out, len(data)))
    return 0


def cmd_check(ns, kv, ext):
    targets = []
    if kv.get("all"):
        targets = E.discover_stores()
    else:
        files, _, _ = _read_rows(ns, {**kv, "group": True, "store": None})
        targets = files or [E.store_path(ns["store_abs"])]
    tinv = twarn = 0
    for t in targets:
        rows, issues = E.check_store(t, ns)
        inv = [i for i in issues if i["level"] == "invalid"]
        warn = [i for i in issues if i["level"] == "warn"]
        tinv += len(inv)
        twarn += len(warn)
        print("%s %-60s 行 %3d ｜ invalid %2d ｜ warn %2d" % (
            "OK  " if not inv else "FAIL", os.path.basename(os.path.dirname(t)) or t,
            len(rows), len(inv), len(warn)))
        for i in (inv + warn)[: int(kv.get("show") or 2)]:
            print("      L%-4s %-14s %s" % (i.get("line"), i["code"], i.get("msg", "")[:78]))
    print("\n合计：invalid %d ｜ warn %d ｜ 库 %d" % (tinv, twarn, len(targets)))
    return 4 if tinv else 0


def cmd_path(ns, kv, ext):
    fp = E.store_path(ns["store_abs"])
    print("命名空间：%s（%s）" % (ns["ns"], ns.get("label")))
    print("档案目录：%s" % os.path.dirname(fp))
    print("档案文件：%s%s" % (fp, "" if os.path.exists(fp) else "（尚未建立）"))
    print("档案模板：%s" % ns.get("profile"))
    if ns.get("pkg_from"):
        print("包区分字段：%s" % ns["pkg_from"])
    if ns.get("group") != ns["ns"]:
        print("聚合组：%s" % "、".join(NS.stores_in_group(ns["group"])))
    return 0


def cmd_selftest(ns, kv, ext):
    rows, issues = E.check_store(ns["store_abs"], ns)
    inv = [i for i in issues if i["level"] == "invalid"]
    print("库：%s" % E.store_path(ns["store_abs"]))
    print("行：%d ｜ invalid %d ｜ warn %d" % (len(rows), len(inv), len(issues) - len(inv)))
    print("引擎：%s %s" % (E.NAME, E.VERSION))
    ok = not inv
    if ext is not None and hasattr(ext, "selftest"):
        ok = ext.selftest({"ns": ns}) and ok
    print("自检：%s" % ("通过" if ok else "未通过"))
    return 0 if ok else 4


def cmd_namespaces(ns, kv, ext):
    for name in NS.all_names():
        d = NS.get(name)
        mark = "*" if name == ns["ns"] else " "
        print("%s %-26s %-14s %-14s %s" % (mark, name, d.get("label", ""),
                                           d.get("profile"), d["store_abs"]))
    for k, why in NS.SKIP.items():
        print("  %-26s %-14s %s" % (k, "（未登记）", why))
    return 0


GENERIC = {"record": cmd_record, "feedback": cmd_feedback, "list": cmd_list,
           "show": cmd_show, "stats": cmd_stats, "report": cmd_report,
           "export": cmd_export, "check": cmd_check, "path": cmd_path,
           "selftest": cmd_selftest, "namespaces": cmd_namespaces}

HELP = """%(label)s · 成长档案（引擎 mingli-growth %(ver)s）

  python grow.py record   [--data JSON|--file F|--stdin] [--domain D --claim 断语 ...]
  python grow.py feedback --id ID --verdict 应验|部分应验|不应验|存疑 [--note 事由]
  python grow.py list     [--limit N] [--domain D] [--verdict V]
  python grow.py show     --id ID
  python grow.py stats    [--by domain|method|section|条目字段]
  python grow.py report   [--out 报告.md] [--by 字段]
  python grow.py export   --out all.json
  python grow.py check    [--all]
  python grow.py path     看档案在哪
  %(extra)s
档案：%(store)s
"""


def main(ns_name, argv=None):
    ns = NS.get(ns_name)
    argv = list(sys.argv[1:] if argv is None else argv)
    ext = _load_ext(ns)
    subs = {}
    if ext is not None and hasattr(ext, "subcommands"):
        subs = ext.subcommands() or {}

    if not argv or argv[0] in ("-h", "--help", "help"):
        print(HELP % {"label": ns.get("label"), "ver": E.VERSION,
                      "store": E.store_path(ns["store_abs"]),
                      "extra": ("  " + "  ".join(sorted(subs)) + "\n") if subs else ""})
        for k, v in E.PROFILES.items():
            print("  模板 %-12s %s" % (k, v["desc"]))
        return 0

    cmd, rest = argv[0], argv[1:]
    kv = _scan(rest)
    kv.setdefault("store", None)

    fn = GENERIC.get(cmd) or subs.get(cmd)
    if fn is None:
        sys.stderr.write("没有子命令：%s（可用：%s）\n" % (cmd, " / ".join(sorted(GENERIC) + sorted(subs))))
        return 2
    try:
        if cmd in subs and cmd not in GENERIC:
            return fn(rest, {"ns": ns, "ext": ext, "kv": kv}) or 0
        return fn(ns, kv, ext) or 0
    except ValueError as e:
        sys.stderr.write("拒绝：%s\n" % e)
        return 2
    except FileNotFoundError as e:
        sys.stderr.write("找不到文件：%s\n" % e)
        return 2


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.stderr.write("用法：python shell.py <命名空间> [子命令]\n"
                         "      python shell.py onboard <包名> [--write]   接入新包\n")
        sys.exit(2)
    if sys.argv[1] in ("onboard", "adopt"):
        from growth.onboard import onboard_cli
        sys.exit(onboard_cli(sys.argv[2:]))
    sys.exit(main(sys.argv[1], sys.argv[2:]))
