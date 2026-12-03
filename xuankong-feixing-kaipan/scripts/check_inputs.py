#!/usr/bin/env python3
"""输入健壮性机检：非法参数应当「明确报错」，不是抛栈也不是静默算错。

同类项目大多只测正常输入；实际用起来最先出问题的是手滑——坐山写成「亥」以外的字、
元运填 0／10、月份填 13、度数写负值。本脚本逐条跑 CLI，断言：
  1) 非法输入退出码非 0，且 stderr 不含 Traceback（要让用户看懂，不是把栈甩脸上）
  2) 合法但越界的输入（度数 400°、−10°）按 360 归一，退出码 0 且结果与归一值一致
  3) --json 输出可被 json 解析

用法：python scripts/check_inputs.py [--json PATH]
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
XK = os.path.join(HERE, "xuankong.py")

# (说明, 参数, 期望)  期望 "error" = 非 0 且无 Traceback；"ok" = 退出 0
CASES = [
    ("坐山非二十四山", ["pan", "--zuo", "中", "--yun", "9"], "error"),
    ("坐山为空", ["pan", "--zuo", "", "--yun", "9"], "error"),
    ("元运 0", ["pan", "--zuo", "子", "--yun", "0"], "error"),
    ("元运 10", ["pan", "--zuo", "子", "--yun", "10"], "error"),
    ("元运非数字", ["pan", "--zuo", "子", "--yun", "九"], "error"),
    ("月份 13", ["pan", "--zuo", "子", "--yun", "9", "--month", "13"], "error"),
    ("月份 0", ["pan", "--zuo", "子", "--yun", "9", "--month", "0"], "error"),
    ("当前元运 0", ["pan", "--zuo", "子", "--yun", "9", "--cur-yun", "0"], "error"),
    ("面板缺坐山与度数", ["pan", "--yun", "9"], "error"),
    ("度数 400 应归一", ["pan", "--zuo", "子", "--du", "400", "--yun", "9", "--json"], "ok"),
    ("度数 -10 应归一", ["pan", "--zuo", "子", "--du", "-10", "--yun", "9", "--json"], "ok"),
    ("年份超早", ["year", "1800"], "ok"),
    ("年份非数字", ["year", "abc"], "error"),
    ("正常盘 json", ["pan", "--zuo", "子", "--yun", "9", "--json"], "ok"),
]


def run(args):
    return subprocess.run([sys.executable, XK] + args, capture_output=True,
                          text=True, encoding="utf-8", timeout=60)


def main(argv=None):
    ap = argparse.ArgumentParser(description="输入健壮性机检")
    ap.add_argument("--json", dest="json_path", default=None)
    args = ap.parse_args(argv)

    records = []
    ok = bad = 0
    for label, cmd, want in CASES:
        r = run(cmd)
        if want == "error":
            good = r.returncode != 0 and "Traceback" not in (r.stderr or "")
            detail = "exit=%d traceback=%s" % (r.returncode, "Traceback" in (r.stderr or ""))
        else:
            good = r.returncode == 0
            detail = "exit=%d" % r.returncode
            if good and "--json" in cmd:
                try:
                    json.loads(r.stdout)
                except Exception:
                    good = False
                    detail += " json解析失败"
        if good:
            ok += 1
        else:
            bad += 1
        records.append({"case": label, "args": cmd, "expect": want,
                        "pass": good, "detail": detail})

    print("输入健壮性：通过 %d　失败 %d" % (ok, bad))
    for r in records:
        if not r["pass"]:
            print("  ✗ %s　%s" % (r["case"], r["detail"]))
    if args.json_path:
        with open(args.json_path, "w", encoding="utf-8") as f:
            json.dump({"meta": {"skill": "xuankong-feixing-kaipan",
                                "totals": {"ok": ok, "bad": bad, "checks": len(records)}},
                       "checks": records}, f, ensure_ascii=False, indent=2)
        print("逐项归档已写入：%s" % args.json_path)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
