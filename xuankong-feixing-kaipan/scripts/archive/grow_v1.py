#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""玄空风水成长档案引擎 v1.0（案例 — 反馈 — 校准）

配套技能：`xuankong-feixing-kaipan`
- 排盘靠 `xuankong.py`
- **成长靠本模块**：把每次看宅的坐向、元运、格局、断语、布局建议落成档案；
  事主反馈回填后自动算分科命中率、出反例清单、出规则修订提案。

三层闭环：
  ① 案例层  record   看完一宅 → 落一条：坐向 + 立极运 + 格局 + 各科断语 + 证据等级
  ② 反馈层  feedback 事后回填 → 应验 / 部分应验 / 不应验 / 待验 / 无法验证
  ③ 校准层  stats / report / check → 分科命中率 → 反例 → 盘面复算校验
  索引层  index   → 一页总表：把散在目录里的案例与盘面 HTML 归到一处

玄空特有：`check` 会用 xuankong 按存档参数**重算整盘**，逐案比对格局与
九宫山向星。任何一条不符，说明当初排错、或口径换了——
玄空最常见的错误就是排盘错与口径混用，这一条是本档案库最值钱的功能。

档案库默认落在**用户数据目录** `~/.workbuddy/skill-data/xuankong-feixing-kaipan/`，
不在技能包内——技能升级会整目录替换，写在包里等于把用户资产交给下一次升级。
可用环境变量 `XUANKONG_GROW_DIR` 或 `--dir` 指向别处。
档案是**不可重建的个人资产**：脚本只增不改，搬移前请单独备份。
旧版曾写在 `<skill>/成长/`，首次运行会自动**复制**到新位置（只复制、不删除源目录）。

零第三方依赖（纯标准库）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent

# 旧版把档案写在技能包内；升级会覆盖，故迁出
LEGACY_DIR = SKILL_ROOT / "成长"


def default_dir():
    """档案库默认位置：用户数据目录。

    不放在 `<skill>/成长/`，因为技能升级会整目录替换，用户攒了几年的
    宅档会跟着没了。`XUANKONG_GROW_DIR` 与 `--dir` 仍可覆盖。
    """
    return Path.home() / ".workbuddy" / "skill-data" / "xuankong-feixing-kaipan"


DEFAULT_DIR = default_dir()

CASE_FILE = "案例库.jsonl"
REPORT_FILE = "校准报告.md"
LOG_FILE = "规则修订日志.md"
README_FILE = "README.md"
INDEX_FILE = "宅档总表.html"
INDEX_MD_FILE = "宅档总表.md"

# 科目：与 SKILL.md 五步流程 + 布局层一一对应
ALLOWED_ITEMS = ["排盘", "立极", "兼向", "格局", "旺衰",
                 "财", "丁", "健康", "婚姻", "学业", "事业",
                 "布局", "化解", "应期", "禁忌", "其他"]
ITEM_ALIAS = {
    "起盘": "排盘", "盘面": "排盘", "坐向": "排盘",
    "元运": "立极", "运": "立极", "入运": "立极",
    "替卦": "兼向", "下卦": "兼向", "起星": "兼向",
    "四格局": "格局", "旺山旺向": "格局", "双星会向": "格局",
    "双星会坐": "格局", "上山下水": "格局",
    "山星": "丁", "人丁": "丁",
    "向星": "财", "财运": "财", "求财": "财",
    "疾病": "健康", "病": "健康", "身体": "健康",
    "感情": "婚姻", "夫妻": "婚姻",
    "读书": "学业", "考试": "学业", "文昌": "学业",
    "工作": "事业", "升迁": "事业", "贵人": "事业",
    "功能": "布局", "分区": "布局", "房间": "布局", "床位": "布局",
    "化煞": "化解", "五黄": "化解", "二黑": "化解",
    "流年": "应期", "时间": "应期", "月份": "应期",
    "太岁": "禁忌", "三煞": "禁忌", "动土": "禁忌",
}
LEVELS = ["原文", "通行法", "流派", "今人"]
LEVEL_ALIAS = {
    "原文": "原文", "古法": "原文", "原典": "原文",
    "通行": "通行法", "通行法": "通行法", "通用": "通行法", "沈氏": "通行法",
    "流派": "流派", "派别": "流派",
    "今人": "今人", "现代": "今人", "当代": "今人",
}
RESULT_OK = "应验"
RESULT_PART = "部分应验"
RESULT_BAD = "不应验"
RESULT_PENDING = "待验"
RESULT_NA = "无法验证"
RESULTS = [RESULT_OK, RESULT_PART, RESULT_BAD, RESULT_PENDING, RESULT_NA]

LOG_HEADER = (
    "# 玄空风水 · 规则修订日志\n\n"
    "> 本文件**只增不改**：每次改动追加一条，写明日期、科目、旧规则、新规则、依据案号、裁决人。\n"
    "> 铁律：脚本只**提案**，规则一律**人工**改。玄空的规则改动多半等于**换口径**"
    "（如下卦分界由 4.5° 改 3°、年盘由顺飞改逆飞），一改则历史结论全部作废，须单列版本。\n\n"
    "| 日期 | 科目 | 变更 | 口径版本 | 依据案号 | 裁决人 |\n"
    "|---|---|---|---|---|---|\n"
)

README_HEADER = """# 成长档案库（玄空风水）

本目录由 `scripts/grow_xuankong.py` 读写，是**不可重建的个人资产**。
默认位置 `~/.workbuddy/skill-data/xuankong-feixing-kaipan/`，**不在技能包内**——技能升级不会带走它。

| 文件 | 说明 |
|---|---|
| `案例库.jsonl` | 唯一数据源。每行一个 JSON：`kind=case`（案例）或 `kind=feedback`（反馈）。**只增不改**。 |
| `校准报告.md` | `grow report` 生成：分科命中率 + 反例清单 + 候选提案。 |
| `宅档总表.html` / `.md` | `grow index` 生成：一页列出全部宅的坐向、格局、反馈状态，并自动关联目录里的盘面 HTML。**派生视图，可随时重生成**。 |
| `规则修订日志.md` | 人工维护。脚本只追加提案，不改规则。 |

## 三条铁律

1. **只增不改**：案例与反馈都是 append-only。要修正，追加一条新记录。
2. **脚本不裁决**：命中率只是数字，规则改不改由人定。
3. **起盘参数必录**：`zuo / yun / jian` 三个字段必须填，否则 `check` 无法复算。
   **玄空最常见的错误是排盘错与口径混用**，没有参数就无法事后追责。

## 常用命令

```bash
python scripts/grow_xuankong.py record --zuo 子 --yun 9 --year 2026 \\
  --du 180 --jian --when "丙午年 九运宅" \\
  --item 格局=双星会坐旺丁不旺财 --level 格局=通行法 \\
  --item 财=向首收水则财可通 --level 财=通行法

python scripts/grow_xuankong.py feedback X001 --result 应验 --note "年底签下两单"
python scripts/grow_xuankong.py stats
python scripts/grow_xuankong.py check      # 复算全部盘面
python scripts/grow_xuankong.py report
python scripts/grow_xuankong.py index      # 一页总表（宅多了靠它找盘）
```
"""


# ---------------------------------------------------------------- 基础
def migrate_legacy(target):
    """把旧位置 `<skill>/成长/` 的档案复制到新位置。

    只复制、不删除：源目录留着由人自行清理，脚本不做破坏性动作。
    新位置已有档案库时不动，避免覆盖用户的新数据。
    """
    if target == LEGACY_DIR or not LEGACY_DIR.is_dir():
        return
    if (target / CASE_FILE).exists() or not (LEGACY_DIR / CASE_FILE).exists():
        return
    target.mkdir(parents=True, exist_ok=True)
    moved = []
    for name in (CASE_FILE, REPORT_FILE, LOG_FILE):
        src = LEGACY_DIR / name
        if src.exists():
            shutil.copy2(src, target / name)
            moved.append(name)
    if moved:
        print("已从旧位置迁出档案（只复制、源目录保留）：%s → %s" % (LEGACY_DIR, target))
        print("  迁移文件：%s" % "、".join(moved))


def resolve_dir(arg_dir):
    if arg_dir:
        return Path(arg_dir).expanduser().resolve()
    env = os.environ.get("XUANKONG_GROW_DIR")
    if env:
        return Path(env).expanduser().resolve()
    d = DEFAULT_DIR.expanduser().resolve()
    migrate_legacy(d)
    return d


def paths(d):
    return {
        "dir": d,
        "case": d / CASE_FILE,
        "report": d / REPORT_FILE,
        "log": d / LOG_FILE,
        "readme": d / README_FILE,
        "index": d / INDEX_FILE,
        "indexmd": d / INDEX_MD_FILE,
    }


def ensure_dir(d, quiet=False):
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        print("⚠ 档案库目录无法写入：%s" % d, file=sys.stderr)
        print("  原因：%s" % e, file=sys.stderr)
        print("  办法：用 --dir 指定一个可写目录，或设环境变量 XUANKONG_GROW_DIR。", file=sys.stderr)
        sys.exit(2)
    p = paths(d)
    if not p["readme"].exists():
        p["readme"].write_text(README_HEADER, encoding="utf-8")
    if not p["log"].exists():
        p["log"].write_text(LOG_HEADER, encoding="utf-8")
    if not quiet:
        print("档案库：%s" % d)


def load(d):
    p = paths(d)
    if not p["case"].exists():
        return []
    recs = []
    with p["case"].open(encoding="utf-8") as f:
        for ln, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                recs.append(json.loads(line))
            except json.JSONDecodeError as e:
                print("⚠ 第 %d 行损坏，已跳过：%s" % (ln, e), file=sys.stderr)
    return recs


def append(d, rec):
    p = paths(d)
    with p["case"].open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def norm_item(s):
    s = (s or "").strip()
    if s in ALLOWED_ITEMS:
        return s
    if s in ITEM_ALIAS:
        return ITEM_ALIAS[s]
    for k, v in ITEM_ALIAS.items():
        if k in s:
            return v
    raise ValueError("未知科目：%r（可用：%s）" % (s, "、".join(ALLOWED_ITEMS)))


def norm_level(s):
    s = (s or "").strip()
    if s in LEVELS:
        return s
    if s in LEVEL_ALIAS:
        return LEVEL_ALIAS[s]
    raise ValueError("未知证据等级：%r（可用：%s）" % (s, "、".join(LEVELS)))


def cases_of(recs):
    return [r for r in recs if r.get("kind") == "case"]


def feedbacks_of(recs, case_id):
    return [r for r in recs if r.get("kind") == "feedback" and r.get("case") == case_id]


def resolve_case(d, token):
    cs = cases_of(load(d))
    token = (token or "").strip().upper()
    for c in cs:
        if c["id"].upper() == token:
            return c
    if token.isdigit():
        i = int(token) - 1
        if 0 <= i < len(cs):
            return cs[i]
    raise ValueError("找不到案例：%r" % token)


def next_id(d, kind="X"):
    cs = cases_of(load(d))
    n = 0
    for c in cs:
        try:
            n = max(n, int(str(c["id"])[1:]))
        except Exception:
            pass
    return "%s%03d" % (kind, n + 1)


def parse_items(raw_items, raw_levels):
    lv_map = {}
    for spec in raw_levels or []:
        if "=" not in spec:
            raise ValueError("--level 格式应为 科目=等级，收到：%r" % spec)
        k, v = spec.split("=", 1)
        lv_map[norm_item(k)] = norm_level(v)
    out = []
    for spec in raw_items or []:
        if "=" not in spec:
            raise ValueError("--item 格式应为 科目=断语，收到：%r" % spec)
        k, v = spec.split("=", 1)
        item = norm_item(k)
        out.append({"item": item, "call": v.strip(),
                    "level": lv_map.get(item, "通行法")})
    return out


# ---------------------------------------------------------------- ① record
def cmd_record(a):
    d = resolve_dir(a.dir)
    ensure_dir(d, quiet=True)

    sys.path.insert(0, str(SCRIPT_DIR))
    import xuankong as X

    zuo = a.zuo
    if a.du is not None and not zuo:
        shan, off, jian, _ = X.shan_by_degree(a.du)
        zuo = X.opposite(shan) if a.du_is_xiang else shan
        if not a.jian:
            a.jian = jian
    if not zuo:
        raise ValueError("必须给 --zuo 或 --du")
    if not 1 <= a.yun <= 9:
        raise ValueError("--yun 必须是 1-9")

    pan = X.build_pan(zuo, a.yun, jian=bool(a.jian))
    cells = pan["cells"]

    # 存盘面摘要，便于 check 逐宫比对
    snapshot = {str(g): "%d/%d" % (cells[str(g)]["shan"], cells[str(g)]["xiang"])
                for g in range(1, 10)}

    items = parse_items(a.item, a.level)
    if not items:
        print("⚠ 没有断语条目，本次只登记起盘。")

    cid = a.id or next_id(d, a.prefix or "X")
    rec = {
        "kind": "case",
        "id": cid,
        "ts": datetime.now().isoformat(timespec="seconds"),
        "when": a.when or "",
        "zuo": zuo,
        "xiang": pan["xiang"],
        "du": a.du,
        "du_is_xiang": bool(a.du_is_xiang),
        "yun": a.yun,
        "jian": bool(a.jian),
        # 替卦口径：v2 起可四选。缺省按 jian 反推，保证旧案兼容
        "ti_mode": getattr(a, "ti_mode", None) or ("tigua" if a.jian else "loose"),
        "year": a.year,
        "pattern": pan["pattern"]["key"],
        "cells": snapshot,
        "items": items,
        "note": a.note or "",
        "version": "沈氏通行法·替卦%s／年月顺飞" % (
            {"loose": "4.5°宽", "strict": "3°严", "xiagua": "强制下卦",
             "tigua": "强制替卦"}.get(getattr(a, "ti_mode", None) or
                                    ("tigua" if a.jian else "loose"), "4.5°宽")),
    }
    append(d, rec)
    print("✅ 已登记 %s" % cid)
    print("   %d 运 %s山%s向（%s）　格局：%s" % (
        a.yun, zuo, pan["xiang"], "兼向·替卦" if a.jian else "下卦·正向",
        pan["pattern"]["key"]))
    if a.year:
        s = X.shen_sha(a.year)
        print("   %d 年 %s：五黄落 %s，太岁 %s，三煞 %s" % (
            a.year, s["gz"], X.GONG_NAME[s["wu_huang_gong"]],
            s["tai_sui"], "".join(s["san_sha"])))
    for it in items:
        print("   - [%s] %s：%s" % (it["level"], it["item"], it["call"]))


# ---------------------------------------------------------------- ② feedback
def cmd_feedback(a):
    d = resolve_dir(a.dir)
    ensure_dir(d, quiet=True)
    c = resolve_case(d, a.case)
    if a.result not in RESULTS:
        raise ValueError("--result 只能是：%s" % "、".join(RESULTS))

    targets = [norm_item(x) for x in (a.item or [])] or [it["item"] for it in c["items"]]
    rec = {
        "kind": "feedback",
        "case": c["id"],
        "ts": datetime.now().isoformat(timespec="seconds"),
        "when": a.when or datetime.now().strftime("%Y-%m-%d"),
        "result": a.result,
        "items": targets,
        "note": a.note or "",
    }
    append(d, rec)
    print("✅ %s 反馈已登记：%s（%s）" % (c["id"], a.result, "、".join(targets)))
    if a.result == RESULT_BAD and a.note:
        print("   反例已入档。同类反例累积 ≥3 条，`report` 会出调规则提案。")


# ---------------------------------------------------------------- list / show
def _latest_result(recs, cid, item):
    for f in reversed(feedbacks_of(recs, cid)):
        if item in f["items"]:
            return f["result"]
    return None


MARK = {RESULT_OK: "✓", RESULT_PART: "~", RESULT_BAD: "✗",
        RESULT_PENDING: "…", RESULT_NA: "?"}


def cmd_list(a):
    d = resolve_dir(a.dir)
    recs = load(d)
    cs = cases_of(recs)
    if not cs:
        print("（档案库为空）%s" % d)
        return
    print("%-6s %-24s %-16s %-8s %-8s %s" % (
        "编号", "断语明细", "坐向", "元运", "格局", "问事"))
    for c in cs:
        detail = []
        for it in c["items"]:
            res = _latest_result(recs, c["id"], it["item"])
            detail.append("%s%s" % (it["item"], MARK.get(res, "·")))
        print("%-6s %-24s %-16s %-8s %-8s %s" % (
            c["id"], " ".join(detail) or "—",
            "%s山%s向" % (c["zuo"], c["xiang"]),
            "%d运%s" % (c["yun"], "兼" if c["jian"] else ""),
            c["pattern"], (c.get("when") or c.get("note") or "")[:22]))
    print("\n共 %d 案　（✓应验 ~部分 ✗不应 …待验 ?无法 ·未回填）" % len(cs))


def cmd_show(a):
    d = resolve_dir(a.dir)
    c = resolve_case(d, a.case)
    sys.path.insert(0, str(SCRIPT_DIR))
    import xuankong as X

    print("=" * 62)
    print("%s　登记于 %s" % (c["id"], c["ts"]))
    print("=" * 62)
    print("坐向　：%s山%s向（%s）" % (c["zuo"], c["xiang"],
                                  "兼向·替卦" if c["jian"] else "下卦·正向"))
    if c.get("du") is not None:
        print("度数　：%s°%s" % (c["du"], "（向首）" if c.get("du_is_xiang") else "（坐山）"))
    print("元运　：%d 运（%s）" % (c["yun"], X.SAN_YUAN[c["yun"]]))
    print("格局　：%s" % c["pattern"])
    print("口径　：%s" % c.get("version", "—"))
    if c.get("year"):
        s = X.shen_sha(c["year"])
        print("流年　：%d %s　五黄 %s　太岁 %s　三煞 %s" % (
            c["year"], s["gz"], X.GONG_NAME[s["wu_huang_gong"]],
            s["tai_sui"], "".join(s["san_sha"])))
    if c.get("note"):
        print("备注　：%s" % c["note"])

    print("\n盘面（山/向）：")
    gr = X.GRID
    for row in gr:
        print("   " + "   ".join(
            "%s%-2s" % (X.GONG_NAME[g], c["cells"][str(g)]) for g in row))

    print("\n断语：")
    for it in c["items"]:
        print("  [%s] %-4s %s" % (it["level"], it["item"], it["call"]))

    fbs = feedbacks_of(load(d), c["id"])
    print("\n反馈时间线：")
    if not fbs:
        print("  （无）")
    for f in fbs:
        print("  %s  %s  %s  %s" % (f["when"], f["result"],
                                    "、".join(f["items"]), f.get("note") or ""))


# ---------------------------------------------------------------- ③ stats
def _tally(recs):
    tally = {}
    for c in cases_of(recs):
        for it in c["items"]:
            t = tally.setdefault(it["item"], {r: 0 for r in RESULTS})
            res = _latest_result(recs, c["id"], it["item"])
            if res is None:
                continue
            t[res] += 1
    return tally


def _hit(t):
    denom = t[RESULT_OK] + t[RESULT_PART] + t[RESULT_BAD]
    if denom == 0:
        return None, denom
    return (t[RESULT_OK] + t[RESULT_PART] * 0.5) / denom, denom


def cmd_stats(a):
    d = resolve_dir(a.dir)
    recs = load(d)
    cs = cases_of(recs)
    if not cs:
        print("（档案库为空）")
        return
    tally = _tally(recs)
    print("=" * 74)
    print("玄空风水 · 分科命中率　（共 %d 案）" % len(cs))
    print("=" * 74)
    print("%-6s %5s %5s %5s %5s %5s %8s" % ("科目", "应验", "部分", "不应", "待验", "无法", "命中率"))
    print("-" * 74)
    rows = [(k, tally[k]) for k in ALLOWED_ITEMS if k in tally]
    if not rows:
        print("（尚无已回填的反馈）")
        return
    for k, t in rows:
        h, n = _hit(t)
        print("%-6s %5d %5d %5d %5d %5d %8s" % (
            k, t[RESULT_OK], t[RESULT_PART], t[RESULT_BAD],
            t[RESULT_PENDING], t[RESULT_NA],
            "%.0f%%" % (h * 100) if h is not None else "—"))
    tot = {r: sum(t[r] for t in tally.values()) for r in RESULTS}
    h, n = _hit(tot)
    print("-" * 74)
    print("%-6s %5d %5d %5d %5d %5d %8s" % (
        "合计", tot[RESULT_OK], tot[RESULT_PART], tot[RESULT_BAD],
        tot[RESULT_PENDING], tot[RESULT_NA],
        "%.0f%%" % (h * 100) if h is not None else "—"))
    print("\n口径：命中率＝（应验＋部分×0.5）÷ 已验数；待验与无法验证不计入分母。")
    print("⚠ 样本 <10 时数字无统计意义，只作自我对照。")


def cmd_report(a):
    d = resolve_dir(a.dir)
    recs = load(d)
    cs = cases_of(recs)
    tally = _tally(recs)

    lines = ["# 玄空风水 · 校准报告", "",
             "> 生成时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M"),
             "> 案例总数：%d" % len(cs), ""]

    lines += ["## 一、分科命中率", "",
              "| 科目 | 应验 | 部分 | 不应 | 待验 | 无法 | 命中率 |",
              "|---|---|---|---|---|---|---|"]
    for k in ALLOWED_ITEMS:
        if k not in tally:
            continue
        t = tally[k]
        h, n = _hit(t)
        lines.append("| %s | %d | %d | %d | %d | %d | %s |" % (
            k, t[RESULT_OK], t[RESULT_PART], t[RESULT_BAD],
            t[RESULT_PENDING], t[RESULT_NA],
            "%.0f%%" % (h * 100) if h is not None else "—"))
    lines.append("")

    # 反例
    lines += ["## 二、反例清单", ""]
    bad = []
    for c in cs:
        for f in feedbacks_of(recs, c["id"]):
            if f["result"] == RESULT_BAD:
                bad.append((c, f))
    if not bad:
        lines.append("（无）")
    else:
        lines.append("| 案号 | 科目 | 坐向 | 元运 | 格局 | 原断 | 备注 |")
        lines.append("|---|---|---|---|---|---|---|")
        for c, f in bad:
            calls = {it["item"]: it["call"] for it in c["items"]}
            for k in f["items"]:
                lines.append("| %s | %s | %s山%s向 | %d运 | %s | %s | %s |" % (
                    c["id"], k, c["zuo"], c["xiang"], c["yun"], c["pattern"],
                    calls.get(k, "—"), f.get("note") or ""))
    lines.append("")

    # 格局分布
    lines += ["## 三、格局与坐向分布（自省用）", ""]
    pat = {}
    for c in cs:
        pat[c["pattern"]] = pat.get(c["pattern"], 0) + 1
    lines += ["| 格局 | 案数 |", "|---|---|"]
    for k, v in sorted(pat.items(), key=lambda x: -x[1]):
        lines.append("| %s | %d |" % (k, v))
    lines.append("")
    if pat and all(k in ("双星会向", "双星会坐", "平局") for k in pat) and len(cs) >= 5:
        lines.append("> 提示：所看之宅集中在双星会向 / 会坐 / 平局。"
                     "这与九运二十四山正向下卦的数学性质一致（九运无旺山旺向）。"
                     "若样本全是同一元运，命中率不能外推到其他元运。")
        lines.append("")

    # 证据等级
    lines += ["## 四、证据等级分布", ""]
    lv = {x: 0 for x in LEVELS}
    for c in cs:
        for it in c["items"]:
            lv[it["level"]] += 1
    lines += ["| 等级 | 条数 |", "|---|---|"]
    for k in LEVELS:
        lines.append("| %s | %d |" % (k, lv[k]))
    n_all = sum(lv.values()) or 1
    lines.append("")
    lines.append("**原文占比：%.0f%%**（%d / %d）" % (lv["原文"] * 100 / n_all, lv["原文"], n_all))
    lines.append("")
    if lv["原文"] * 100 / n_all > 30:
        lines.append("> ⚠ 原文占比偏高。玄空真正有原典支撑的只有三元九运、二十四山、"
                     "替卦诀与紫白诀几处，格局判定与布局原则基本属通行法。"
                     "「原文」标得过多，多半是把通行法当古法记了，回核 `05` §二。")
        lines.append("")

    # 提案
    lines += ["## 五、候选命题（★脚本只提案，规则一律人工改）", ""]
    props = 0
    for k in ALLOWED_ITEMS:
        t = tally.get(k)
        if not t:
            continue
        h, n = _hit(t)
        if n < 3:
            continue
        if h is not None and h < 0.5:
            props += 1
            lines.append("**%s**：命中率 %.0f%%（已验 %d 条）。→ 先查是「排盘错」「口径混用」"
                         "还是「断语本身不成立」，三者处置完全不同。" % (k, h * 100, n))
            lines.append("")
        elif h is not None and h >= 0.8 and n >= 10:
            props += 1
            lines.append("**%s**：命中率 %.0f%%（已验 %d 条）。→ 样本已够，可沉淀进 references。"
                         % (k, h * 100, n))
            lines.append("")
    if props == 0:
        lines.append("（样本不足或表现平稳，暂不提案）")
    lines.append("")

    lines += ["## 六、下一步", "",
              "- `check` 跑一遍，确认所有存档盘面可复算（**玄空最常见的错误是排盘错**）",
              "- 反例先分三类：排盘错 / 口径错 / 断语错。**三类不能混着总结**",
              "- 改动前先在 `规则修订日志.md` 记一条，写明口径版本与依据案号",
              ""]

    p = paths(d)
    p["report"].write_text("\n".join(lines), encoding="utf-8")
    print("✅ 报告已生成：%s" % p["report"])
    print("   案例 %d　反例 %d　提案 %d" % (len(cs), len(bad), props))


# ---------------------------------------------------------------- check
def cmd_check(a):
    """按存档参数复算整盘，逐案比对格局与九宫山向星。"""
    d = resolve_dir(a.dir)
    sys.path.insert(0, str(SCRIPT_DIR))
    import xuankong as X

    cs = cases_of(load(d))
    if not cs:
        print("（档案库为空）")
        return
    ok = bad = skip = 0
    print("=" * 72)
    print("盘面复算校验　（%d 案）" % len(cs))
    print("=" * 72)
    for c in cs:
        try:
            pan = X.build_pan(c["zuo"], int(c["yun"]), jian=bool(c.get("jian")))
        except Exception as e:
            skip += 1
            print("⊘ %s 无法复算：%s" % (c["id"], e))
            continue
        diff = []
        if pan["pattern"]["key"] != c["pattern"]:
            diff.append("格局：存档 %s ≠ 复算 %s" % (c["pattern"], pan["pattern"]["key"]))
        old = c.get("cells") or {}
        for g in range(1, 10):
            now = "%d/%d" % (pan["cells"][str(g)]["shan"], pan["cells"][str(g)]["xiang"])
            if old.get(str(g)) and old[str(g)] != now:
                diff.append("%s宫：存档 %s ≠ 复算 %s" % (X.GONG_NAME[g], old[str(g)], now))
        if diff:
            bad += 1
            print("✗ %s" % c["id"])
            for x in diff:
                print("    " + x)
        else:
            ok += 1
    print("-" * 72)
    print("一致 %d　不一致 %d　无法复算 %d" % (ok, bad, skip))
    if bad:
        print("\n⚠ 不一致有两种：当初排错了，或中途换了口径。"
              "两种都要查，别默认是脚本错。")


def cmd_path(a):
    d = resolve_dir(a.dir)
    p = paths(d)
    print("档案库目录：%s" % d)
    print("  存在：%s" % ("是" if d.exists() else "否"))
    for k in ("case", "report", "log", "readme"):
        print("  %-8s %s  %s" % (k, "✓" if p[k].exists() else "✗", p[k]))
    print("  %-8s %s  %s" % ("index", "✓" if p["index"].exists() else "✗", p["index"]))


# ---------------------------------------------------------------- ④ index
def _charts(d):
    """扫描档案库里已生成的盘面 HTML，按文件名里的坐向／元运／案号归案。

    文件名是唯一线索，所以只认能解析出「X山Y向」的；解析不出的照样列出，
    归到「未归案」，宁可让人看见，也不静默丢掉。
    """
    sys.path.insert(0, str(SCRIPT_DIR))
    import xuankong as X

    shan_cls = "".join(X.SHAN)
    pat_zuo = re.compile(r"([%s])山([%s])向" % (shan_cls, shan_cls))
    pat_yun = re.compile(r"([1-9])\s*运")
    pat_id = re.compile(r"\b([A-Z]{1,3}\d{2,4})\b")

    out = []
    if not d.exists():
        return out
    for f in sorted(d.rglob("*.html")):
        if f.name == INDEX_FILE:
            continue
        stem = f.stem
        m = pat_zuo.search(stem)
        y = pat_yun.search(stem)
        i = pat_id.search(stem)
        out.append({
            "path": f,
            "name": f.name,
            "zuo": m.group(1) if m else None,
            "xiang": m.group(2) if m else None,
            "yun": int(y.group(1)) if y else None,
            "cid": i.group(1) if i else None,
            "rel": os.path.relpath(f, d),
        })
    return out


def _attach_charts(cs, charts):
    """一案可挂多张盘：报告、开盘器、叠了户型图的版本。"""
    for c in cs:
        hits = []
        for ch in charts:
            ok = False
            if ch["cid"] and ch["cid"].upper() == c["id"].upper():
                ok = True
            elif ch["zuo"] == c["zuo"] and ch["xiang"] == c["xiang"]:
                ok = ch["yun"] in (None, c["yun"])
            if ok:
                hits.append(ch)
        c["_charts"] = hits
        for ch in hits:
            ch["_used"] = True


def _status(recs, c):
    """一案一状态：有反例最要紧，其次待验，最后未回填。"""
    fbs = feedbacks_of(recs, c["id"])
    if not fbs:
        return "未回填", "none"
    res = [_latest_result(recs, c["id"], it["item"]) for it in c["items"]]
    res = [r for r in res if r]
    if RESULT_BAD in res:
        return "有反例", "bad"
    if RESULT_PART in res:
        return "部分应验", "part"
    if res and all(r == RESULT_OK for r in res):
        return "应验", "ok"
    if RESULT_NA in res and len(res) == 1:
        return "无法验证", "none"
    return "待验", "pend"


def _index_rows(d):
    recs = load(d)
    cs = cases_of(recs)
    charts = _charts(d)
    _attach_charts(cs, charts)
    return recs, cs, charts


def _index_md(d, cs, charts):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = ["# 玄空宅档总表", "",
             "> 生成：%s　｜　档案库：`%s`　｜　共 %d 案" % (ts, d, len(cs)),
             "> 本页由 `grow_xuankong.py index` 生成，每次重跑覆盖；**数据源是 `案例库.jsonl`，别手改这页**。", ""]
    if not cs:
        lines += ["（档案库为空。看完一宅先 `record`，再跑 `index`。）", ""]
        return "\n".join(lines)

    lines += ["| 案号 | 登记 | 坐向 | 元运 | 格局 | 断语 | 状态 | 盘面文件 |",
              "|---|---|---|---|---|---|---|---|"]
    for c in cs:
        st, _ = _status(load(d), c)
        names = "、".join(ch["name"] for ch in c["_charts"]) or "—"
        lines.append("| %s | %s | %s山%s向%s | %d运 | %s | %d 条 | %s | %s |" % (
            c["id"], (c.get("ts") or "")[:10], c["zuo"], c["xiang"],
            "（兼）" if c.get("jian") else "", c["yun"], c["pattern"],
            len(c["items"]), st, names))
    lines.append("")

    orphan = [ch for ch in charts if not ch.get("_used")]
    if orphan:
        lines += ["## 未归案的盘面文件", "",
                  "文件名里解析不出对应坐向，或名里的坐向与任何案例都不合。"
                  "要么补登记案例，要么把文件名改成 `玄空宅命盘_X山Y向_N运.html` 的格式。", ""]
        for ch in orphan:
            lines.append("- `%s`" % ch["rel"])
        lines.append("")
    return "\n".join(lines)


def _index_html(d, cs, charts):
    """一页总表。自包含、无外链、可打印，拷到手机上也能看。"""
    import html as H

    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    recs = load(d)
    n = len(cs)
    filled = len([c for c in cs if feedbacks_of(recs, c["id"])])
    tally = _tally(recs)
    tot = {r: sum(t[r] for t in tally.values()) for r in RESULTS}
    hit, denom = _hit(tot) if tally else (None, 0)
    bad = len([c for c in cs if _status(recs, c)[1] == "bad"])
    orphan = [ch for ch in charts if not ch.get("_used")]

    def esc(s):
        return H.escape(str(s))

    rows = []
    for c in cs:
        st, cls = _status(recs, c)
        links = []
        for ch in c["_charts"]:
            href = ch["rel"].replace(os.sep, "/")
            links.append('<a href="%s">%s</a>' % (esc(href), esc(ch["name"])))
        rows.append(
            "<tr>"
            "<td class=id>%s</td>"
            "<td class=dim>%s</td>"
            "<td><b>%s山%s向</b>%s</td>"
            "<td class=c>%d运</td>"
            "<td>%s</td>"
            "<td class=c>%d</td>"
            "<td><span class='tag %s'>%s</span></td>"
            "<td class=dim>%s</td>"
            "</tr>" % (
                esc(c["id"]), esc((c.get("ts") or "")[:10]),
                esc(c["zuo"]), esc(c["xiang"]),
                "（兼）" if c.get("jian") else "",
                c["yun"], esc(c["pattern"]), len(c["items"]),
                cls, esc(st), "　".join(links) or "—"))

    if not cs:
        body = ("<div class=empty><p><b>档案库为空。</b></p>"
                "<p>看完一宅先登记，再回来跑本页：</p>"
                "<pre>python scripts/grow_xuankong.py record --zuo 子 --yun 9 "
                "--year 2026 --item 格局=双星会坐旺丁不旺财 --level 格局=通行法</pre>"
                "<p>登记后 <code>index</code> 会把这宅的坐向、格局、断语、"
                "反馈状态与盘面文件名汇到一页。</p></div>")
    else:
        body = ("<table><thead><tr><th>案号</th><th>登记</th><th>坐向</th>"
                "<th>元运</th><th>格局</th><th>断语</th><th>状态</th>"
                "<th>盘面文件</th></tr></thead><tbody>%s</tbody></table>"
                % "".join(rows))

    orph = ""
    if orphan:
        orph = ("<h2>未归案的盘面文件</h2><p class=note>文件名里解析不出坐向，"
                "或名里的坐向与任何案例都不合。要么补登记，要么把文件名改成 "
                "<code>玄空宅命盘_X山Y向_N运.html</code>。</p><ul>%s</ul>"
                % "".join("<li><code>%s</code></li>" % esc(ch["rel"]) for ch in orphan))

    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>玄空宅档总表</title>
<style>
:root{--bg:#f7f6f2;--card:#fff;--ink:#1d1d1b;--dim:#6b6a66;--line:#e2ded4;
--ok:#2f7d4f;--bad:#a83a2c;--part:#8a6a1f;--pend:#3d5c8a;--none:#8a8880}
@media(prefers-color-scheme:dark){:root{--bg:#17181a;--card:#1f2124;--ink:#eceae4;
--dim:#9c9a94;--line:#33363b;--ok:#5fbf87;--bad:#e07a68;--part:#d0b26a;
--pend:#7fa6d8;--none:#8a8880}}
*{box-sizing:border-box}
body{margin:0;padding:28px 20px 60px;background:var(--bg);color:var(--ink);
font:15px/1.62 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1080px;margin:0 auto}
h1{font-size:22px;margin:0 0 6px;letter-spacing:.02em}
.sub{color:var(--dim);font-size:13px;margin-bottom:22px}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:22px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:12px 16px;min-width:112px}
.card .k{color:var(--dim);font-size:12px}
.card .v{font-size:22px;font-weight:600;margin-top:2px}
table{width:100%%;border-collapse:collapse;background:var(--card);
border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid var(--line);font-size:14px}
th{background:rgba(128,128,128,.07);font-weight:600;font-size:13px;white-space:nowrap}
tr:last-child td{border-bottom:0}
td.c,th.c{text-align:center}
td.id{font-family:ui-monospace,Consolas,monospace;font-weight:600}
td.dim{color:var(--dim);font-size:13px}
.tag{display:inline-block;padding:1px 8px;border-radius:20px;font-size:12px;
border:1px solid currentColor;white-space:nowrap}
.tag.ok{color:var(--ok)}.tag.bad{color:var(--bad)}.tag.part{color:var(--part)}
.tag.pend{color:var(--pend)}.tag.none{color:var(--none)}
a{color:inherit;text-decoration:none;border-bottom:1px solid var(--line)}
a:hover{border-bottom-color:currentColor}
.empty{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:22px}
pre{background:rgba(128,128,128,.1);padding:12px;border-radius:8px;overflow-x:auto;font-size:13px}
code{font-family:ui-monospace,Consolas,monospace;font-size:13px}
h2{font-size:16px;margin:26px 0 6px}
.note{color:var(--dim);font-size:13px}
footer{margin-top:30px;color:var(--dim);font-size:12px;line-height:1.7}
@media print{body{background:#fff;padding:0}.card,table{break-inside:avoid}}
</style></head><body><div class="wrap">
<h1>玄空宅档总表</h1>
<div class="sub">生成 %s　·　档案库 %s　·　数据源 案例库.jsonl（本页为派生视图，勿手改）</div>
<div class="cards">
<div class="card"><div class="k">案例</div><div class="v">%d</div></div>
<div class="card"><div class="k">已回填</div><div class="v">%d</div></div>
<div class="card"><div class="k">反例</div><div class="v">%d</div></div>
<div class="card"><div class="k">命中率</div><div class="v">%s</div></div>
</div>
%s
%s
<footer>命中率只对已回填的科目计算（应验记 1、部分应验记 0.5，待验与无法验证不计分母）。<br>
一宅多张盘时按文件名里的「X山Y向」自动归案；归不上就落到下方「未归案」，不会静默丢弃。</footer>
</div></body></html>""" % (
        esc(ts), esc(d), n, filled, bad,
        ("%.0f%%" % (hit * 100)) if hit is not None else "—",
        body, orph)


def cmd_index(a):
    d = resolve_dir(a.dir)
    ensure_dir(d, quiet=True)
    recs, cs, charts = _index_rows(d)
    p = paths(d)

    md = _index_md(d, cs, charts)
    p["indexmd"].write_text(md, encoding="utf-8")
    html_doc = _index_html(d, cs, charts)
    p["index"].write_text(html_doc, encoding="utf-8")

    if not cs:
        print("（档案库为空）已生成空表：%s" % p["index"])
        print("  先 record 登记第一宅，再跑 index。")
        return

    print("%-6s %-12s %-14s %-6s %-10s %-8s %s" % (
        "编号", "坐向", "格局", "元运", "状态", "断语", "盘面"))
    for c in cs:
        st, _ = _status(recs, c)
        print("%-6s %-12s %-14s %-6s %-10s %-8s %s" % (
            c["id"], "%s山%s向%s" % (c["zuo"], c["xiang"], "兼" if c.get("jian") else ""),
            c["pattern"], "%d运" % c["yun"], st,
            "%d条" % len(c["items"]),
            "、".join(ch["name"] for ch in c["_charts"]) or "—"))
    orphan = [ch for ch in charts if not ch.get("_used")]
    print("\n共 %d 案　盘面 %d 份（未归案 %d）" % (len(cs), len(charts), len(orphan)))
    print("总表：%s" % p["index"])
    print("同源 Markdown：%s" % p["indexmd"])


# ---------------------------------------------------------------- selftest
def selftest():
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="xk_grow_"))
    print("自检目录：%s" % tmp)

    class A:
        pass

    def mk(**kw):
        o = A()
        o.dir = str(tmp)
        o.id = None
        o.prefix = "X"
        o.when = ""
        o.zuo = "子"
        o.du = None
        o.du_is_xiang = False
        o.yun = 9
        o.jian = False
        o.year = 2026
        o.note = ""
        o.item = []
        o.level = []
        o.case = None
        o.result = None
        for k, v in kw.items():
            setattr(o, k, v)
        return o

    # 空库也要能出表（这是最常见的真实状态：刚装好，一案未登）
    cmd_index(mk())

    cmd_record(mk(when="九运宅", item=["格局=双星会坐旺丁不旺财", "财=收水则财通"],
                  level=["格局=通行法", "财=通行法"]))
    cmd_record(mk(zuo="午", yun=8, jian=True, when="八运兼向宅",
                  item=["格局=双星会向"], level=["格局=流派"]))
    cmd_feedback(mk(case="X001", result=RESULT_OK, item=["格局"], note="入住三年添丁"))
    cmd_feedback(mk(case="X001", result=RESULT_BAD, item=["财"], note="生意未起"))
    cmd_feedback(mk(case="X002", result=RESULT_PENDING, item=None))
    cmd_list(mk())
    cmd_stats(mk())
    cmd_report(mk())
    cmd_check(mk())
    cmd_show(mk(case="X001"))
    cmd_path(mk())

    # 索引：放两真盘一假盘，验证「按坐向归案」与「归不上不丢」
    (tmp / "玄空宅命盘_子山午向_9运.html").write_text("<html>X001</html>", encoding="utf-8")
    (tmp / "玄空宅命盘_午山子向_8运.html").write_text("<html>X002</html>", encoding="utf-8")
    (tmp / "乱名盘.html").write_text("<html>no</html>", encoding="utf-8")
    cmd_index(mk())
    idx = (tmp / INDEX_FILE).read_text(encoding="utf-8")
    assert "X001" in idx and "X002" in idx, "索引漏案"
    assert "乱名盘" in idx, "未归案的盘被静默丢了"
    assert idx.count("<tr>") >= 3, "索引表体为空"
    print("   索引校验：两案归案、一处未归案，均正确")

    print("\n✅ 自检完成")


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(prog="grow_xuankong",
                                description="玄空风水成长档案（案例—反馈—校准）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_dir(p):
        p.add_argument("--dir",
                       help="档案库目录（默认 ~/.workbuddy/skill-data/xuankong-feixing-kaipan）")

    pr = sub.add_parser("record", help="① 登记案例（看完一宅必做）")
    add_dir(pr)
    pr.add_argument("--zuo", help="坐山，如 子")
    pr.add_argument("--du", type=float, help="度数（配合 --du-is-xiang 则视为向首度）")
    pr.add_argument("--du-is-xiang", action="store_true")
    pr.add_argument("--yun", required=True, type=int, help="立极元运 1-9")
    pr.add_argument("--jian", action="store_true", help="兼向·替卦")
    pr.add_argument("--ti-mode", choices=["loose", "strict", "xiagua", "tigua"],
                    default="loose",
                    help="替卦口径（loose ±4.5°／strict ±3°／xiagua 强制下卦／tigua 强制替卦）")
    pr.add_argument("--year", type=int, help="流年（用于五黄太岁三煞）")
    pr.add_argument("--when", help="时间或宅况说明（自由文本）")
    pr.add_argument("--item", action="append", help="科目=断语，可重复")
    pr.add_argument("--level", action="append", help="科目=等级（原文/通行法/流派/今人）")
    pr.add_argument("--note", help="备注")
    pr.add_argument("--id", help="指定案号（默认自动 X001…）")
    pr.add_argument("--prefix", default="X", help="案号前缀，默认 X")
    pr.set_defaults(func=cmd_record)

    pf = sub.add_parser("feedback", help="② 回填反馈（最重要的动作）")
    add_dir(pf)
    pf.add_argument("case", help="案号，如 X001")
    pf.add_argument("--result", required=True, help="应验/部分应验/不应验/待验/无法验证")
    pf.add_argument("--item", action="append", help="只针对某科目反馈，可重复；缺省为全部")
    pf.add_argument("--when", help="应验日期（默认今天）")
    pf.add_argument("--note", help="具体发生了什么")
    pf.set_defaults(func=cmd_feedback)

    pl = sub.add_parser("list", help="列出全部案例")
    add_dir(pl)
    pl.set_defaults(func=cmd_list)

    ps = sub.add_parser("show", help="看单案详情与反馈时间线")
    add_dir(ps)
    ps.add_argument("case")
    ps.set_defaults(func=cmd_show)

    pt = sub.add_parser("stats", help="③ 分科命中率")
    add_dir(pt)
    pt.set_defaults(func=cmd_stats)

    pp = sub.add_parser("report", help="③ 生成校准报告（含反例与提案）")
    add_dir(pp)
    pp.set_defaults(func=cmd_report)

    pc = sub.add_parser("check", help="盘面复算校验（查排盘错与口径变更）")
    add_dir(pc)
    pc.set_defaults(func=cmd_check)

    pa = sub.add_parser("path", help="打印档案库位置")
    add_dir(pa)
    pa.set_defaults(func=cmd_path)

    pi = sub.add_parser("index", help="④ 生成宅档总表（一页看全部宅与盘面）")
    add_dir(pi)
    pi.set_defaults(func=cmd_index)

    pst = sub.add_parser("selftest", help="自检（临时目录跑全流程）")
    pst.set_defaults(func=lambda a: selftest())

    a = ap.parse_args(argv)
    # 不给默认值，交给 resolve_dir 依次判：--dir → XUANKONG_GROW_DIR → 用户数据目录。
    # 原写法在这里硬塞 DEFAULT_DIR，会把环境变量顶掉。
    a.func(a)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("错误：%s" % e, file=sys.stderr)
        sys.exit(1)
