# -*- coding: utf-8 -*-
"""mingli-growth · 成长档案引擎

一条数据一行 JSON（append-only，不改写历史）。引擎只管「存、查、校、统」，
不判断命理对错。

四条硬规矩（写进校验器，不靠自觉）：
  1. domain 只能一个值——「婚姻|居住」这种跨域择一，判 invalid。
  2. 必须有可核查窗口（window / target_year / yingshi / gz / month 任一）。
  3. claim / duan 不许空；原行永不改写，改判只能追加 feedback 行。
  4. id 全局唯一，重复即 invalid——防止一事两记、虚增样本。
"""

import io
import json
import os
import re
from datetime import datetime

NAME = "mingli-growth"
VERSION = "1.1.0"
STORE_FILE = "cases.jsonl"

VERDICT = {"hit": "应验", "partial": "部分应验", "miss": "不应验",
           "pending": "未验", "void": "存疑／作废"}
_VERDICT_IN = {v: k for k, v in VERDICT.items()}
_VERDICT_IN.update({"作废": "void", "未到": "pending", "未答": "pending",
                    "invalid": "void",    # 旧台账用 invalid 记作废
                    "future": "pending",  # 未到期
                    "excluded": "void"})  # 明示不计分

# 跨包通用别名（有争议的包级词表放 namespaces.verdict_map，不放这里）
VERDICT_COMMON = {"应验": "hit", "准": "hit", "中": "hit",
                  "部分应验": "partial", "半验": "partial", "部分准": "partial",
                  "不应验": "miss", "不准": "miss", "不中": "miss", "失误": "miss",
                  "未验": "pending", "待验": "pending",
                  "存疑": "void", "作废": "void", "不计": "void", "无效": "void"}

# 「禁跨域择一」立规日：此日之前的旧账只告警，不倒填罪名
RULE_DATE = "2026-11-16"

REQUIRED = ("id", "domain", "claim")
ENVELOPE_FILL = ("pkg", "kind")   # 引擎可补全，缺失只告警，不判 invalid
WINDOW_KEYS = ("window", "target_year", "yingshi", "month", "gz", "year")
CROSS_DOMAIN = re.compile(r"[|、/／,，+＋]")

PROFILES = {
    "prediction": {
        "desc": "预判台账：一条一个可核查的事前判断",
        "fields": ("subject", "technique", "card", "made_on", "target_year", "gz",
                   "basis", "strength", "pre_registered", "blind", "answer"),
        "required": ("id", "domain", "claim"),
        "conclusion": ("claim",),
        "window": WINDOW_KEYS,
        "domain_rule": True,
    },
    "bazi-case": {
        "desc": "八字命例：一格一例，带四柱与断语",
        "fields": ("skill", "sizhu", "pillars", "gender", "birth", "birth_year",
                   "ge", "quge", "yong", "xiang", "chengpo", "yun", "dayun",
                   "topic", "duan", "basis", "yingshi", "yingqi", "confidence",
                   "tags", "note", "feedback"),
        "required": ("id",),
        "plate": ("sizhu", "pillars"),
        "conclusion": ("duan", "claim", "delivered"),
        "window": ("yingshi", "yingqi", "recent", "dayun", "yun", "target_year"),
        "domain_rule": False,
    },
    "meihua-case": {
        "desc": "梅花卦例：一卦一例",
        "fields": ("skill", "method", "question", "qigua", "ben_gua", "hu_gua",
                   "bian_gua", "dong_yao", "ti_gua", "yong_gua", "duan",
                   "yingshi", "confidence", "tags", "note", "feedback"),
        "required": ("id",),
        "plate": ("ben_gua", "qigua"),
        "conclusion": ("duan",),
        "window": ("yingshi", "qigua"),
        "domain_rule": False,
    },
    "entry-case": {
        "desc": "条文式记录：一条口诀／条文的落地验证",
        "fields": ("skill", "entry", "claim", "applied_to", "result", "evidence",
                   "note", "history"),
        "required": ("id",),
        "conclusion": ("claim", "result"),
        "window": ("applied_to", "target_year"),
        "domain_rule": False,
    },
    "sanming-case": {
        "desc": "三命通会类：中文键盘面＋分层打分",
        "fields": ("skill", "四柱", "性别", "生日", "layers", "sims", "per_v",
                   "lane", "total", "feedback", "note"),
        "required": ("id",),
        "plate": ("四柱",),
        "conclusion": ("total", "lane"),
        "window": ("生日",),
        "domain_rule": False,
    },
    "naming-case": {
        "desc": "起名／评名案例：一盘一名，记盘面约束、候选、取舍与后续反馈",
        "fields": ("skill", "route", "surname", "gender", "birth", "sizhu", "day_master",
                   "strength", "yong", "ji", "tiaohou", "name", "chosen", "candidates",
                   "score", "manual", "xiangxie", "dian", "wuxing", "veto", "reason",
                   "adopted", "tags", "note", "feedback"),
        "required": ("id",),
        "plate": ("sizhu", "birth"),
        "conclusion": ("chosen", "name", "score"),
        "window": ("birth", "sizhu"),
        "domain_rule": False,
    },
    "free": {"desc": "自定义：只校验信封（id）", "fields": (),
             "required": ("id",), "conclusion": (), "window": WINDOW_KEYS,
             "domain_rule": False},
}

BASE_KEYS = set(REQUIRED) | set(ENVELOPE_FILL) | {"ts", "verdict", "verdict_on", "basis", "note",
                             "kind", "profile", "tags", "ref", "score_w"}


def _now():
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def store_path(path):
    return path if path.endswith(".jsonl") else os.path.join(path, STORE_FILE)


def read_store(path, ns=None):
    """读一个库。ns 给了就按命名空间补 pkg（含 pkg_from 字段优先）。

    只读，不改盘。旧结构（内嵌 feedback 对象/数组、中文键）原样保留，
    判定折算放在 effective() 里做——视图可以兼容，历史不许改写。
    """
    fp = store_path(path)
    rows, errs = [], []
    if not os.path.exists(fp):
        return rows, errs
    pkg_from = (ns or {}).get("pkg_from")
    with io.open(fp, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                if not r.get("pkg"):
                    if pkg_from and r.get(pkg_from):
                        r["pkg"] = r[pkg_from]
                    elif ns:
                        r["pkg"] = ns.get("pkg") or "unassigned"
                    else:
                        r["pkg"] = r.get("technique") or r.get("subject") or "unassigned"
                if not r.get("kind"):
                    r["kind"] = "feedback" if (r.get("ref") or r.get("case")) else (
                        "prediction" if "target_year" in r else "case")
                r["_line"], r["_file"] = i, fp
                rows.append(r)
            except ValueError:
                errs.append({"code": "BAD_JSON", "line": i, "file": fp,
                             "msg": "第 %d 行 JSON 解析失败" % i, "level": "invalid"})
    return rows, errs


def norm_verdict(v, default="pending", vmap=None):
    if v in VERDICT:
        return v
    if vmap and v in vmap:
        return vmap[v]
    return _VERDICT_IN.get(v, VERDICT_COMMON.get(v, default))


def _embedded(row, vmap=None):
    """行内自带的判定（旧结构）。返回 None 表示没有。

    认三种旧写法：
      {"feedback": {"result": "应验"}}   梅花六件套
      {"result": "一致"}                 entry-case 条文验证
      {"verdict": "hit"}                 新写法
    """
    v = row.get("verdict")
    if v not in (None, ""):
        return norm_verdict(v, None, vmap)
    fb = row.get("feedback")
    if isinstance(fb, dict):
        v = fb.get("result") or fb.get("verdict")
        if v not in (None, ""):
            return norm_verdict(v, None, vmap)
    elif isinstance(fb, list) and fb:
        # 分条反馈（一条命例挂多条 findings），不能折算成单一判定
        return None
    v = row.get("result")
    if isinstance(v, str) and v in (VERDICT_COMMON if not vmap else {**VERDICT_COMMON, **vmap}):
        return norm_verdict(v, None, vmap)
    return None


def validate(row, profile="free", vmap=None):
    e, w = [], []
    if row.get("kind") == "feedback":
        if not (str(row.get("ref", "") or "").strip() or str(row.get("case", "") or "").strip()):
            e.append({"code": "MISSING", "field": "ref", "msg": "feedback 缺 ref（指向哪条判读）"})
        if norm_verdict(row.get("verdict") or row.get("result"), None, vmap) is None:
            e.append({"code": "BAD_VERDICT", "msg": "feedback 的 verdict 非法"})
        return e, w

    p = PROFILES.get(profile, PROFILES["free"])

    for k in p["required"]:
        if not str(row.get(k, "") or "").strip():
            e.append({"code": "MISSING", "field": k, "msg": "必填字段缺失：%s" % k})
    for k in ENVELOPE_FILL:
        if not str(row.get(k, "") or "").strip():
            w.append({"code": "FILLABLE", "field": k,
                      "msg": "缺 %s，读取时按 %s 补全（不判 invalid）"
                             % (k, "technique/subject" if k == "pkg" else "档案模板")})

    if p.get("plate") and not any(str(row.get(k, "") or "").strip() for k in p["plate"]):
        w.append({"code": "NO_PLATE", "msg": "无盘面字段（需有 %s 之一）" % " / ".join(p["plate"])})

    if p["conclusion"] and not any(str(row.get(k, "") or "").strip() for k in p["conclusion"]):
        e.append({"code": "NO_CONCLUSION",
                  "msg": "无结论字段（需有 %s 之一）" % " / ".join(p["conclusion"])})

    if not any(str(row.get(k, "") or "").strip() for k in p["window"]):
        w.append({"code": "NO_WINDOW", "msg": "无任何可核查窗口（需有 %s 之一）" % " / ".join(p["window"][:4])})

    dom = str(row.get("domain", "") or "")
    if p["domain_rule"] and dom and CROSS_DOMAIN.search(dom):
        made = str(row.get("made_on", "") or "")
        if made and made < RULE_DATE:
            w.append({"code": "CROSS_DOMAIN_LEGACY", "field": "domain",
                      "msg": "跨域「%s」——写于 %s，早于立规日 %s，作历史遗留不追" % (dom, made, RULE_DATE)})
        else:
            e.append({"code": "CROSS_DOMAIN", "field": "domain",
                      "msg": "跨域择一：「%s」含分隔符，一条记录只能落一个领域" % dom})

    v = row.get("verdict")
    ev = _embedded(row, vmap)
    if v in (None, "") and ev is not None:
        # 旧结构（feedback.result / result）已带判定，不算缺
        pass
    elif v in (None, ""):
        w.append({"code": "NO_VERDICT", "msg": "缺 verdict，按 pending 计"})
    elif norm_verdict(v, None, vmap) is None:
        e.append({"code": "BAD_VERDICT", "msg": "verdict 非法：%s" % v})

    if row.get("pre_registered") is None and "pre_registered" in p["fields"]:
        w.append({"code": "NO_PREREG", "msg": "缺 pre_registered，无法区分事前／事后"})
    if "basis" in p["fields"] and not str(row.get("basis", "") or "").strip():
        w.append({"code": "NO_BASIS", "msg": "缺判据（basis），结论不可复查"})

    unknown = [k for k in row if not k.startswith("_") and k not in BASE_KEYS and k not in p["fields"]]
    if unknown:
        w.append({"code": "EXTRA_FIELDS",
                  "msg": "非模板字段：%s（允许，统计不计）" % ", ".join(sorted(unknown)[:6])})
    return e, w


def guess_profile(row):
    if row.get("kind") == "feedback":
        return "free"
    k = set(row)
    if "target_year" in k:
        return "prediction"
    if "四柱" in k:
        return "sanming-case"
    if "entry" in k:
        return "entry-case"
    if "ben_gua" in k:
        return "meihua-case"
    if "sizhu" in k or "pillars" in k:
        return "bazi-case"
    if "claim" in k and "domain" in k:
        return "prediction"
    return "free"


def next_id(rows, prefix="REC", day=None):
    """按 <前缀>-<YYYYMMDD>-<NNN> 取下一个号。同库同日递增，不回收空号。"""
    day = day or datetime.now().strftime("%Y%m%d")
    head = "%s-%s-" % (prefix, day)
    n = 0
    for r in rows:
        rid = str(r.get("id", ""))
        if rid.startswith(head):
            try:
                n = max(n, int(rid[len(head):]))
            except ValueError:
                pass
    return "%s%03d" % (head, n + 1)


def append(store_dir, row, profile=None, ns=None):
    """追加一条。id 冲突即拒绝，绝不覆盖历史。"""
    ns = ns or {}
    if ns:
        row.setdefault("pkg", row.get(ns.get("pkg_from") or "", "") or ns.get("pkg") or "")
    os.makedirs(os.path.dirname(store_path(store_dir)) or ".", exist_ok=True)
    rows, _ = read_store(store_dir, ns or None)
    ids = {r.get("id") for r in rows}
    if not row.get("id"):
        if ns:
            row["id"] = next_id(rows, ns.get("id_prefix") or "REC")
        else:
            stem = (re.sub(r"[^A-Za-z0-9]", "", str(row.get("pkg", "REC")))[:10] or "REC").upper()
            n = len(rows) + 1
            while "%s-%04d" % (stem, n) in ids:
                n += 1
            row["id"] = "%s-%04d" % (stem, n)
    if row["id"] in ids:
        raise ValueError("id 已存在：%s（历史不可改写，改判请用 feedback）" % row["id"])
    row.setdefault("ts", _now())
    row.setdefault("kind", "prediction" if (profile or ns.get("profile")) == "prediction" else "case")
    if not row.get("verdict"):
        row["verdict"] = _embedded(row, ns.get("verdict_map")) or "pending"
    prof = profile or ns.get("profile") or guess_profile(row)
    e, _ = validate(row, prof, ns.get("verdict_map"))
    if e:
        raise ValueError("校验未过：" + "；".join(x["msg"] for x in e))
    with io.open(store_path(store_dir), "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def add_feedback(store_dir, ref, verdict, note="", on=None, ns=None, extras=None):
    """追加判读，原行不动。同一 ref 多条时，后写者为准。"""
    ns = ns or {}
    vmap = ns.get("verdict_map") or {}
    rows, _ = read_store(store_dir, ns or None)
    hit = [r for r in rows if r.get("id") == ref]
    if not hit:
        raise ValueError("ref 不存在：%s" % ref)
    v = norm_verdict(verdict, None, vmap)
    if v is None:
        raise ValueError("verdict 非法：%s（可用 %s 或本包词表 %s）"
                         % (verdict, "/".join(VERDICT), "/".join(vmap) or "无"))
    n = sum(1 for r in rows if r.get("kind") == "feedback"
            and (r.get("ref") or r.get("case")) == ref) + 1
    src = hit[0]
    row = {"id": "FB-%s-%02d" % (ref, n), "kind": "feedback", "ref": ref,
           "pkg": src.get("pkg", ""),
           "domain": src.get("domain") or src.get("topic") or src.get("section") or "",
           "claim": "判读：%s" % VERDICT[v],
           "verdict": v, "input": verdict, "verdict_on": on or _now()[:10],
           "ts": _now(), "note": note}
    for k, v in (extras or {}).items():
        if k not in row and v not in (None, "", True):
            row[k] = v
    return append(store_dir, row, "free", ns or None)


def _feedback_rows(rows):
    return [r for r in rows if r.get("kind") == "feedback"]


def _inline_feedback(row):
    """行内 feedback 数组（命学三家写法）：[{item, result, ...}]。"""
    fb = row.get("feedback")
    if isinstance(fb, list):
        return [x for x in fb if isinstance(x, dict) and (x.get("result") or x.get("verdict"))]
    return []


def units(rows, vmap=None, exclude_items=()):
    """把库拆成「可判读单元」。

    一条记录一个单元；若该库的反馈是分条的（反馈行带 item，或行内 feedback 数组
    带 item），就按「记录×科目」拆——否则一条命例挂十条科目反馈会被压成一个判定，
    命中率立刻失真。

    返回 [{"id", "item", "verdict", "row"}]。
    """
    cases = [r for r in rows if r.get("kind") != "feedback"]
    latest, itemed = {}, False
    for f in _feedback_rows(rows):
        ref = f.get("ref") or f.get("case")
        if not ref:
            continue
        item = f.get("item") or None
        itemed = itemed or bool(item)
        latest[(ref, item)] = norm_verdict(f.get("verdict") or f.get("result"), "pending", vmap)
    for c in cases:
        for x in _inline_feedback(c):
            itemed = True
            latest[(c.get("id"), x.get("item"))] = norm_verdict(
                x.get("result") or x.get("verdict"), "pending", vmap)

    out = []
    if itemed:
        # 分条反馈：一条反馈就是一个样本。不按 (记录,科目) 去重——
        # 同一命例同一科目下常挂着多道题（紫微真题就是「题26A/题27B」逐题记），
        # 去重会把 195 条压成 101 条，命中率随之失真。
        for f in _feedback_rows(rows):
            if not f.get("item"):
                continue
            if f.get("item") in exclude_items:
                continue
            ref = f.get("ref") or f.get("case")
            out.append({"id": ref, "item": f.get("item"), "row": _case_of(cases, ref),
                        "verdict": norm_verdict(f.get("verdict") or f.get("result"),
                                                "pending", vmap)})
        for c in cases:
            for x in _inline_feedback(c):
                if x.get("item") in exclude_items:
                    continue
                out.append({"id": c.get("id"), "item": x.get("item"), "row": c,
                            "verdict": norm_verdict(x.get("result") or x.get("verdict"),
                                                    "pending", vmap)})
        covered = {u["id"] for u in out}
        for c in cases:      # 一条反馈都没有的记录仍算未验，别让它消失
            if c.get("id") not in covered:
                out.append({"id": c.get("id"), "item": None,
                            "verdict": _embedded(c, vmap) or "pending", "row": c})
    else:
        for c in cases:
            v = latest.get((c.get("id"), None)) or _embedded(c, vmap) or "pending"
            out.append({"id": c.get("id"), "item": None, "verdict": v, "row": c})
    return out


def _case_of(cases, ref):
    return next((c for c in cases if c.get("id") == ref), {})


def default_by(rows):
    """没指定分组时用什么：分条反馈的库按科目，其余按领域。"""
    for f in _feedback_rows(rows):
        if f.get("item"):
            return "item"
    for c in rows:
        for x in _inline_feedback(c):
            if x.get("item"):
                return "item"
    return "domain"


def effective(rows, vmap=None):
    """算每条记录的当前判读：feedback 行覆盖行内值（末条为准）。

    兼容两种引用写法：`ref`（新）与 `case`（紫微/玄空旧库）。
    行内判定认 `verdict` / `feedback.result` / `result` 三种。
    """
    out = {}
    for r in rows:
        if r.get("kind") == "feedback":
            key = r.get("ref") or r.get("case")
            if key:
                out[key] = norm_verdict(r.get("verdict") or r.get("result"), "pending", vmap)
    res = {}
    for r in rows:
        if r.get("kind") == "feedback":
            continue
        rid = r.get("id")
        v = out.get(rid)
        if v is None:
            v = _embedded(r, vmap)
        res[rid] = v if v is not None else "pending"
    return res


def _key(row, by):
    """分组键。by 支持点路径（如 items.item）与数组展开。"""
    if by in ("domain", "默认"):
        return str(row.get("domain") or (row.get("topic") or row.get("section") or "-"))
    v = row
    for part in str(by).split("."):
        if isinstance(v, dict):
            v = v.get(part)
        elif isinstance(v, list):
            return [str(x.get(part, "-")) if isinstance(x, dict) else str(x) for x in v] or ["-"]
        else:
            return str(v or "-")
    if isinstance(v, (list, tuple)):
        return [str(x) for x in v] or ["-"]
    return str(v if v not in (None, "") else "-")


def raw_stats(rows, by="result"):
    """不做命中率折算，只按原词分布计数。

    用于「文献裁决」类台账：一条条文核出「一致／冲突／修正／存疑」，
    这不是预测命中，硬套应验率只会造出一个假数字。
    """
    agg = {}
    for r in rows:
        if r.get("kind") == "feedback":
            continue
        keys = _key(r, by)
        if not isinstance(keys, list):
            keys = [keys]
        v = r.get("result")
        if v in (None, ""):
            fb = r.get("feedback")
            v = (fb or {}).get("result") if isinstance(fb, dict) else None
        v = v or "-"
        for k in keys:
            a = agg.setdefault((r.get("pkg") or "?", str(k)), {})
            a[str(v)] = a.get(str(v), 0) + 1
    out = []
    for (pkg, k), a in sorted(agg.items()):
        out.append({"pkg": pkg, "domain": k, "counts": a, "n": sum(a.values())})
    return out


def stats(rows, by="domain", vmap=None, exclude_items=(), unit_fn=None):
    """命中率统计。by 可换成任何字段：item / method / skill / ge / section / items.item。

    统计单位是「可判读单元」（见 units）：分条反馈的库按科目算，不被压成整案。
    未验与作废不进分母；部分应验按 0.5 计。
    """
    us = unit_fn(rows, vmap) if unit_fn else units(rows, vmap, exclude_items)
    agg = {}
    for u in us:
        r = u["row"] or {}
        if by in ("item", "科目"):
            keys = [u["item"] or "-"]
        else:
            keys = _key(r, by)
            if not isinstance(keys, list):
                keys = [keys]
        for k in keys:
            a = agg.setdefault((r.get("pkg") or "?", str(k)), dict(
                hit=0, partial=0, miss=0, pending=0, void=0))
            a[u["verdict"]] += 1
    out = []
    for (pkg, dom), a in sorted(agg.items()):
        den = a["hit"] + a["partial"] + a["miss"]
        out.append({"pkg": pkg, "domain": dom, **a, "scored": den,
                    "rate": round((a["hit"] + 0.5 * a["partial"]) / den, 3) if den else None})
    return out


def check_store(path, ns=None):
    """体检。ns 给了就用它的模板与判定词表，否则按行内容猜。"""
    rows, bad = read_store(path, ns)
    issues = list(bad)
    vmap = (ns or {}).get("verdict_map") or {}
    seen = {}
    for r in rows:
        prof = (ns or {}).get("profile") or guess_profile(r)
        e, w = validate(r, prof, vmap=vmap)
        # 旧库字段本来就与模板不同，不逐一报 EXTRA_FIELDS，免得真问题被噪声埋掉
        w = [x for x in w if x["code"] != "EXTRA_FIELDS"]
        for lvl, xs in (("invalid", e), ("warn", w)):
            for x in xs:
                issues.append({**x, "id": r.get("id"), "file": r["_file"],
                               "line": r["_line"], "level": lvl})
        rid = r.get("id")
        if rid in seen:
            issues.append({"code": "DUP_ID", "id": rid, "level": "invalid",
                           "file": r["_file"], "line": r["_line"],
                           "msg": "id 重复：第 %s 行与第 %s 行" % (seen[rid], r["_line"])})
        seen.setdefault(rid, r["_line"])
    return rows, issues


def discover_stores(root=None):
    """扫全机成长库。认三处：<pkg>/grow/、<pkg>/成长/、命名空间登记的外部目录。"""
    root = root or os.path.expanduser("~/.workbuddy/skills")
    out = []
    for d in sorted(os.listdir(root)):
        for sub in ("grow", "成长", os.path.join("engine", "成长")):
            p = os.path.join(root, d, sub, STORE_FILE)
            if os.path.exists(p):
                out.append(p)
    try:
        from . import namespaces as NS
        for ns in NS.all_names():
            p = store_path(NS.get(ns)["store_abs"])
            if os.path.exists(p) and p not in out:
                out.append(p)
    except Exception:
        pass
    return out
