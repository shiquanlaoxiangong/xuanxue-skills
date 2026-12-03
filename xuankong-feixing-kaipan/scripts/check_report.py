#!/usr/bin/env python3
"""静态报告（玄空宅命盘）机检 —— 取值级，不是「有没有写」。

v1.1.0 的这组只问「该写的字段在不在」，问不出「写对没有」。实测就撞上过：
`pan_tu.py --ti-mode strict` 只把「严 3°」印在报告头上，排盘却仍按宽派 4.5° 判，
于是 3.5° 的盘被标成「严 3°」而实际是下卦——**报告在说假话，而字段一个不缺**。
所以本组升级为三路对照：

    用户入参  →  引擎重算（独立再算一次）  →  报告实际写出的值

三者任一不一致即失败。具体断言：

  A. 旁路 JSON 的盘 == 用同一入参独立重算的盘（逐宫山／向／运、格局、兼否）
  B. 报告 HTML 的 data-* 属性 == 独立重算值（立极运／旺衰运／替卦档位／兼否／格局／建成年／测法）
  C. 报告九宫 SVG 里每格印的山星／向星／运星 == 独立重算该宫的值
  D. 必写项的反向保护：data-* 在、可见文字却空着，也算失败

data-* 属性是挂在**显示该值的那一个元素**上的，不是另存一份，所以「HTML 说 X」
与「我们能读到 X」天然是同一件事，不会互相漂移。

用法：python scripts/check_report.py [--json PATH]
退出码 0 表示全过。
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(os.path.dirname(os.path.abspath(__file__)))
SKILL = HERE.parent
PAN = HERE / "pan_tu.py"
sys.path.insert(0, str(HERE))
import xuankong as X  # noqa: E402

# 每份报告都必须出现的**可见文字**（SKILL.md §八「至少给这六项」中可机判的部分）
BASE = [
    ("测量方式", "测法来源"),
    ("替卦档位", "替卦阈值"),
    ("立极", "立极运"),
    ("旺衰按", "旺衰所用元运"),
    ("流年层", "流年层"),
    ("口径说明", "口径声明"),
    ("证据分级", "证据分级"),
    ("【原文】", "证据·原文"),
    ("【通行法】", "证据·通行法"),
    ("【流派】", "证据·流派"),
    ("【今人】", "证据·今人"),
]

# [说明, 参数, 该题特有的可见文字, 期望值]
CASES = [
    ("未传测法·默认档",
     ["--zuo", "子", "--yun", "9", "--year", "2026"],
     [("未测／估算", "默认测法写未测"), ("宽 4.5°", "默认替卦档位")],
     {"measure": "unknown", "ti_mode": "loose", "build_year": None}),

    ("罗盘·严派无度数",
     ["--zuo", "卯", "--yun", "7", "--year", "2026",
      "--measure", "compass", "--ti-mode", "strict"],
     [("罗盘", "罗盘测法"), ("严 3°", "严派档位")],
     {"measure": "compass", "ti_mode": "strict", "build_year": None}),

    ("手机·强制替卦",
     ["--zuo", "子", "--du", "4.6", "--yun", "9", "--year", "2026",
      "--measure", "phone", "--ti-mode", "tigua"],
     [("手机指南针", "手机测法"), ("强制替卦", "强制替卦档位"), ("兼向·替卦", "替卦盘标记")],
     {"measure": "phone", "ti_mode": "tigua", "build_year": None}),

    ("八运·带建成年",
     ["--zuo", "壬", "--yun", "8", "--year", "2026",
      "--build-year", "2010", "--measure", "compass"],
     [("2010", "建成年入报告"), ("罗盘", "罗盘测法")],
     {"measure": "compass", "ti_mode": "loose", "build_year": 2010}),

    # 下面这一对是「档位必须真驱动排盘」的对照组：同 3.5°，严派起替卦、宽派仍下卦。
    # v1.1.0 的教训就是这条曾经只改标签不改盘。
    ("严派 3.5°·必须起替卦",
     ["--zuo", "子", "--du", "3.5", "--yun", "9", "--year", "2026",
      "--measure", "compass", "--ti-mode", "strict"],
     [("严 3°", "严派档位")],
     {"measure": "compass", "ti_mode": "strict", "build_year": None, "must_jian": True}),

    ("宽派 3.5°·必须仍下卦",
     ["--zuo", "子", "--du", "3.5", "--yun", "9", "--year", "2026",
      "--measure", "compass", "--ti-mode", "loose"],
     [("宽 4.5°", "宽派档位")],
     {"measure": "compass", "ti_mode": "loose", "build_year": None, "must_jian": False}),
]

FIELD_RE = re.compile(r"data-field='([a-z0-9-]+)'")
CELL_RE = re.compile(r'data-cell="(\d)" data-role="(shan|xiang|yun)"[^>]*>(\d)</text>')


def html_fields(doc):
    """把挂在元素上的 data-* 读成 {field: {attr: value}}。"""
    out = {}
    for m in FIELD_RE.finditer(doc):
        start = doc.rfind("<", 0, m.start())
        end = doc.find(">", m.end())
        if start < 0 or end < 0:
            continue
        attrs = dict(re.findall(r"data-([a-z0-9-]+)='([^']*)'", doc[start:end + 1]))
        out[attrs.get("field", "")] = attrs
    return out


def html_cells(doc):
    """把九宫 SVG 里印出来的三个星按宫收回。"""
    cells = {}
    for g, role, val in CELL_RE.findall(doc):
        cells.setdefault(int(g), {})[role] = int(val)
    return cells


def main(argv=None):
    ap = argparse.ArgumentParser(description="静态报告取值级机检")
    ap.add_argument("--json", dest="json_path", default=None)
    args = ap.parse_args(argv)

    records = []

    def chk(case, kind, tag, ok, got=None, want=None):
        records.append({"case": case, "kind": kind, "tag": tag, "pass": bool(ok),
                        "got": got, "want": want})

    with tempfile.TemporaryDirectory(prefix="xk_report_") as td:
        for idx, (label, extra, specifics, want) in enumerate(CASES):
            out = pathlib.Path(td) / ("r%d.html" % idx)
            meta_p = pathlib.Path(td) / ("r%d.json" % idx)
            cmd = [sys.executable, str(PAN)] + extra + ["--out", str(out), "--meta", str(meta_p)]
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            if r.returncode != 0 or not out.exists() or not meta_p.exists():
                msg = (r.stderr or r.stdout)[-300:]
                chk(label, "gen", "生成失败", False, msg, "成功")
                for token, meaning in BASE + specifics:
                    chk(label, "text", meaning, False, None, token)
                continue

            body = out.read_text(encoding="utf-8")
            side = json.loads(meta_p.read_text(encoding="utf-8"))

            # ---------- D. 可见文字（存在性；data-* 在而文字空着也算失败）
            for token, meaning in BASE + specifics:
                chk(label, "text", meaning, token in body, None, token)
            for junk in ("undefined", "NaN"):
                chk(label, "text", "无 " + junk, junk not in body, None, "无 " + junk)

            # ---------- A. 独立重算：同一入参再算一遍，与旁路 JSON 的盘比
            a = side["args"]
            rp = X.build_pan(a["zuo"], a["yun"], a["zuo_du"], a["xiang_du"],
                             a["jian_arg"], a["cur_yun"], a["ti_mode"])
            chk(label, "pan", "兼否与重算一致", side["pan"]["jian"] == rp["jian"],
                side["pan"]["jian"], rp["jian"])
            chk(label, "pan", "格局与重算一致",
                side["pan"]["pattern"] == rp["pattern"]["key"],
                side["pan"]["pattern"], rp["pattern"]["key"])
            for g in range(1, 10):
                gotc = side["pan"]["cells"][str(g)]
                wantc = rp["cells"][str(g)]
                same = all(gotc[k] == wantc[k] for k in ("yun", "shan", "xiang"))
                chk(label, "pan", "%d宫 旁路与重算一致" % g, same,
                    [gotc["yun"], gotc["shan"], gotc["xiang"]],
                    [wantc["yun"], wantc["shan"], wantc["xiang"]])

            # ---------- B. 报告写出来的值 == 重算值
            f = html_fields(body)
            expect_wy = X.yun_of_year(a["year"]) if a["year"] else rp["yun"]

            tt = f.get("three-tier", {})
            chk(label, "value", "报告·立极运", tt.get("jidi") == str(rp["yun"]),
                tt.get("jidi"), str(rp["yun"]))
            chk(label, "value", "报告·旺衰运", tt.get("wangshuai") == str(expect_wy),
                tt.get("wangshuai"), str(expect_wy))

            tm = f.get("ti-mode", {})
            chk(label, "value", "报告·替卦档位标签", tm.get("ti-mode") == want["ti_mode"],
                tm.get("ti-mode"), want["ti_mode"])
            # 关键一条：标签上的档位与「这盘到底兼不兼」必须自洽
            chk(label, "value", "报告·档位与盘型自洽",
                tm.get("pan-ti") == ("1" if rp["jian"] else "0"),
                tm.get("pan-ti"), "1" if rp["jian"] else "0")
            if "must_jian" in want:
                chk(label, "value", "报告·该档位下兼否正确",
                    rp["jian"] == want["must_jian"], rp["jian"], want["must_jian"])

            pk = f.get("pan-kind", {})
            chk(label, "value", "报告·盘型行兼否",
                pk.get("pan-ti") == ("1" if rp["jian"] else "0"),
                pk.get("pan-ti"), "1" if rp["jian"] else "0")

            me = f.get("measure", {})
            chk(label, "value", "报告·测法", me.get("measure") == want["measure"],
                me.get("measure"), want["measure"])

            by = f.get("build-year")
            if want["build_year"] is None:
                chk(label, "value", "报告·无建成年时不应出现", by is None,
                    by, None)
            else:
                chk(label, "value", "报告·建成年",
                    (by or {}).get("year") == str(want["build_year"]),
                    (by or {}).get("year"), str(want["build_year"]))

            pt = f.get("pattern", {})
            chk(label, "value", "报告·格局", pt.get("pattern") == rp["pattern"]["key"],
                pt.get("pattern"), rp["pattern"]["key"])

            # ---------- C. 九宫 SVG 印出的星 == 重算该宫的星
            hc = html_cells(body)
            for g in range(1, 10):
                want_c = rp["cells"][str(g)]
                got_c = hc.get(g, {})
                chk(label, "cell", "%d宫 山星" % g, got_c.get("shan") == want_c["shan"],
                    got_c.get("shan"), want_c["shan"])
                chk(label, "cell", "%d宫 向星" % g, got_c.get("xiang") == want_c["xiang"],
                    got_c.get("xiang"), want_c["xiang"])
                chk(label, "cell", "%d宫 运星" % g, got_c.get("yun") == want_c["yun"],
                    got_c.get("yun"), want_c["yun"])

    ok = sum(1 for x in records if x["pass"])
    bad = len(records) - ok
    by_kind = {}
    for x in records:
        k = x["kind"]
        by_kind.setdefault(k, [0, 0])
        by_kind[k][0 if x["pass"] else 1] += 1

    for k in ("text", "pan", "value", "cell", "gen"):
        if k in by_kind:
            name = {"text": "必写文字", "pan": "引擎重算", "value": "报告取值",
                    "cell": "九宫印星", "gen": "生成"}[k]
            print("  %s：通过 %d　失败 %d" % (name, by_kind[k][0], by_kind[k][1]))
    # 汇总行放最后：run_checks.py 取末行当摘要
    print("报告取值级机检：通过 %d　失败 %d" % (ok, bad))
    if bad:
        for x in records:
            if not x["pass"]:
                print("  ✗ %s／%s　got=%r want=%r" % (x["case"], x["tag"], x["got"], x["want"]))

    if args.json_path:
        fps = {}
        for rel in ("scripts/pan_tu.py", "scripts/xuankong.py", "SKILL.md"):
            fps[rel] = hashlib.sha256((SKILL / rel).read_bytes()).hexdigest()
        meta = {
            "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "skill": "xuankong-feixing-kaipan",
            "python": sys.version.split()[0],
            "totals": {"ok": ok, "bad": bad, "checks": len(records)},
            "by_kind": {k: {"ok": v[0], "bad": v[1]} for k, v in by_kind.items()},
            "cases": [{"label": c[0], "args": c[1]} for c in CASES],
            "sha256": fps,
        }
        pathlib.Path(args.json_path).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(args.json_path).write_text(
            json.dumps({"meta": meta, "checks": records}, ensure_ascii=False, indent=2),
            encoding="utf-8")
        print("逐项归档已写入：%s" % args.json_path)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
