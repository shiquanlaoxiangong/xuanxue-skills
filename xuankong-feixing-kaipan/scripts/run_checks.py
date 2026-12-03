#!/usr/bin/env python3
"""一键跑完全部机检（CI 入口）。

五组：引擎自检、双引擎互校、前端与几何、报告取值、输入健壮性。
任一组失败即退出码 1；每组记录耗时。--json DIR 另把逐项归档写到该目录。

用法：
  python scripts/run_checks.py
  python scripts/run_checks.py --json ./check-archives
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(os.path.dirname(os.path.abspath(__file__)))
ROOT = HERE.parent


def suites(json_dir, py, node):
    out = [
        ("引擎自检 selftest", [py, "scripts/xuankong.py", "selftest"], None),
        ("双引擎互校 verify_js", [py, "scripts/verify_js.py"], "verify_js.json"),
        ("前端·几何·落宫 check_app", [node, "scripts/check_app.js"], None),
        ("报告取值 check_report", [py, "scripts/check_report.py"], "check_report.json"),
        ("输入健壮性 check_inputs", [py, "scripts/check_inputs.py"], "check_inputs.json"),
    ]
    if json_dir:
        fixed = []
        for label, cmd, arch in out:
            if arch:
                cmd = cmd + ["--json", str(pathlib.Path(json_dir) / arch)]
            fixed.append((label, cmd))
        return fixed
    return [(label, cmd) for label, cmd, _ in out]


def main(argv=None):
    ap = argparse.ArgumentParser(description="一键机检")
    ap.add_argument("--json", dest="json_dir", default=None,
                    help="把各组逐项归档写到该目录")
    args = ap.parse_args(argv)
    if args.json_dir:
        pathlib.Path(args.json_dir).mkdir(parents=True, exist_ok=True)

    py = sys.executable
    node = "node"
    rows = []
    failed = 0
    print("玄空飞星开盘 · 一键机检")
    print("=" * 60)
    for label, cmd in suites(args.json_dir, py, node):
        t0 = time.time()
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8")
        cost = time.time() - t0
        tail = [l for l in (r.stdout or "").strip().splitlines() if l.strip()]
        summary = tail[-1] if tail else ""
        ok = r.returncode == 0
        if not ok:
            failed += 1
        rows.append({"suite": label, "ok": ok, "seconds": round(cost, 2),
                     "summary": summary, "returncode": r.returncode})
        print("%s %-26s %6.2fs  %s" % ("✓" if ok else "✗", label, cost, summary))
        if not ok:
            for line in (r.stderr or r.stdout or "").strip().splitlines()[-8:]:
                print("    " + line)

    total = round(sum(r["seconds"] for r in rows), 2)
    print("=" * 60)
    print("%d/%d 组通过，共 %.2fs" % (len(rows) - failed, len(rows), total))
    if args.json_dir:
        doc = {"meta": {"generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "python": sys.version.split()[0],
                        "suites": len(rows), "failed": failed, "seconds": total},
               "suites": rows}
        (pathlib.Path(args.json_dir) / "run_checks_summary.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
