# -*- coding: utf-8 -*-
"""mingli-growth 1.1 自检：命名空间 / 分条判读 / 薄壳纪律

跑法：
    python tests/selftest2.py
退出码 0 全绿，1 有失败。不写任何库文件（临时库放 %TEMP%）。
"""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from growth import engine as E      # noqa: E402
from growth import namespaces as NS  # noqa: E402
from growth import shell            # noqa: E402

OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print("%s %s%s" % ("PASS" if cond else "FAIL", name, ("　" + detail) if detail and not cond else ""))


def tmpdir():
    return tempfile.mkdtemp(prefix="growth-test-")


# ---------------------------------------------------------------- 1 登记完整性
def t_registry():
    bad = []
    for ns in NS.all_names():
        try:
            d = NS.get(ns)
        except Exception as e:
            bad.append("%s 解析失败 %s" % (ns, e))
            continue
        parent = os.path.dirname(E.store_path(d["store_abs"]))
        if not os.path.isdir(parent):
            # 首次 record 才建库，这里只要求父目录在（外部数据目录可能也是新建）
            if not os.path.isdir(os.path.dirname(parent)):
                bad.append("%s 档案父目录不存在 %s" % (ns, parent))
        if d["ext"] and not os.path.exists(d["ext_abs"]):
            bad.append("%s ext 不存在 %s" % (ns, d["ext_abs"]))
    check("26 个命名空间全部可解析、路径存在", not bad, "；".join(bad[:3]))
    check("命名空间数目 >= 26", len(NS.all_names()) >= 26, str(len(NS.all_names())))
    check("mingli-dangan 已排除且给了理由", "mingli-dangan" in NS.SKIP)


# ---------------------------------------------------------------- 2 薄壳纪律
def t_shells():
    over, missing = [], []
    for ns in NS.all_names():
        p = os.path.join(NS.ROOT, ns, "scripts", "grow.py")
        if not os.path.exists(p):
            for alt in ("grow_qimen.py", "grow_xuankong.py", "grow_ziwei.py",
                        os.path.join("engine", "zplcore", "grow.py")):
                q = os.path.join(NS.ROOT, ns, "scripts", alt)
                if os.path.exists(q):
                    p = q
                    break
            else:
                q = os.path.join(NS.ROOT, ns, "engine", "zplcore", "grow.py")
                p = q if os.path.exists(q) else None
        if not p:
            missing.append(ns)
            continue
        n = sum(1 for _ in io.open(p, encoding="utf-8"))
        body = io.open(p, encoding="utf-8").read()
        if n > 30 or "shell.main(" not in body:
            over.append("%s(%d行)" % (ns, n))
    check("每个包都有薄壳", not missing, "、".join(missing[:5]))
    check("薄壳 <=30 行且只调 shell.main", not over, "、".join(over[:5]))


def t_help():
    bad = []
    for ns in NS.all_names():
        try:
            r = subprocess.run([sys.executable, os.path.join(ROOT, "growth", "shell.py"), ns],
                               capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                bad.append("%s 退出 %d" % (ns, r.returncode))
        except Exception as e:
            bad.append("%s %s" % (ns, e))
    check("26 个命名空间都能 --help（无参数）退出 0", not bad, "；".join(bad[:3]))


# ---------------------------------------------------------------- 3 分条判读
def t_units_itemed():
    rows = [
        {"id": "C1", "kind": "case", "pkg": "x"},
        {"id": "F1", "kind": "feedback", "ref": "C1", "item": "婚姻", "verdict": "hit"},
        {"id": "F2", "kind": "feedback", "ref": "C1", "item": "婚姻", "verdict": "miss"},
        {"id": "F3", "kind": "feedback", "ref": "C1", "item": "财", "verdict": "partial"},
    ]
    us = E.units(rows)
    check("同案同科两条反馈各算一个样本（不压成 1）", len(us) == 3, str(len(us)))
    st = E.stats(rows, by="item")
    tot = {s["domain"]: (s["hit"], s["partial"], s["miss"]) for s in st}
    check("按科目统计：婚姻 1应1不应、财 1半",
          tot.get("婚姻") == (1, 0, 1) and tot.get("财") == (0, 1, 0), str(tot))


def t_units_case_ref():
    rows = [
        {"id": "C1", "kind": "case", "pkg": "z"},
        {"id": "F1", "kind": "feedback", "case": "C1", "item": "运限", "result": "应验"},
    ]
    us = E.units(rows)
    check("feedback 用 case 字段引用也认", len(us) == 1 and us[0]["verdict"] == "hit", str(us))


def t_units_inline():
    rows = [{"id": "C1", "kind": "case", "pkg": "y",
             "feedback": [{"item": "婚姻", "result": "不应验"},
                          {"item": "其他", "result": "应验"}]}]
    us = E.units(rows)
    check("行内 feedback 数组能拆成分条", len(us) == 2, str(len(us)))
    st = E.stats(rows, by="item")
    check("行内分条统计正确",
          {s["domain"]: s["hit"] for s in st} == {"婚姻": 0, "其他": 1}, str(st))


def t_raw():
    rows = [{"id": "C1", "pkg": "w", "result": "一致"},
            {"id": "C2", "pkg": "w", "result": "冲突"}]
    rs = E.raw_stats(rows, by="result")
    tot = {}
    for s in rs:
        for k, v in s["counts"].items():
            tot[k] = tot.get(k, 0) + v
    check("原词分布不折算成命中率", tot == {"一致": 1, "冲突": 1}, str(tot))


# ---------------------------------------------------------------- 4 存储纪律
def t_append_units():
    d = tmpdir()
    try:
        ns = NS.get("meihua-qigua")
        r1 = E.append(d, {"claim": "测试", "duan": "断", "qigua": "21:00", "skill": "meihua-qigua"},
                      ns=ns)
        check("meihua 的记录按 skill 落 pkg", r1["pkg"] == "meihua-qigua", r1.get("pkg"))
        check("id 用命名空间前缀+日期", r1["id"].startswith("MH-"), r1["id"])
        try:
            E.append(d, {"id": r1["id"], "claim": "重号"}, ns=ns)
            ok = False
        except ValueError:
            ok = True
        check("重号被拒", ok)
        fb = E.add_feedback(d, r1["id"], "应验", "试", ns=ns, extras={"adopted": "木"})
        check("feedback 追加而非改写", fb["kind"] == "feedback" and fb["ref"] == r1["id"])
        check("feedback 附加字段（--adopted）落行", fb.get("adopted") == "木", str(fb))
        rows, _ = E.read_store(d, ns)
        orig = [r for r in rows if r.get("id") == r1["id"]][0]
        check("原行 verdict 未被改写", orig.get("verdict") == "pending", str(orig.get("verdict")))
        check("effective 取 feedback", E.effective(rows)[r1["id"]] == "hit")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_verdict_map():
    d = tmpdir()
    try:
        ns = NS.get("liangxiangrun-bazi")
        r = E.append(d, {"pillars": ["甲子", "乙丑", "丙寅", "丁卯"], "gender": "男",
                         "duan": "断"}, ns=ns)
        fb = E.add_feedback(d, r["id"], "符", ns=ns)
        check("本包词表「符」→ hit", fb["verdict"] == "hit", fb["verdict"])
        try:
            E.add_feedback(d, r["id"], "莫名其妙", ns=ns)
            ok = False
        except ValueError:
            ok = True
        check("本包词表外的判定被拒", ok)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def t_group():
    stores = NS.stores_in_group("meihua")
    check("梅花六件套共 6 个库", len(stores) == 6, str(len(stores)))
    check("库路径已展开 {ns}", all("{ns}" not in s for s in stores))


def t_doc():
    miss = []
    for ns in NS.all_names():
        p = os.path.join(NS.ROOT, ns, "SKILL.md")
        if not os.path.exists(p) or "成长档案" not in io.open(p, encoding="utf-8", errors="replace").read():
            miss.append(ns)
    check("各包 SKILL.md 已标注成长档案", not miss, "、".join(miss[:5]))


def main():
    for fn in (t_registry, t_shells, t_help, t_units_itemed, t_units_case_ref,
               t_units_inline, t_raw, t_append_units, t_verdict_map, t_group, t_doc):
        try:
            fn()
        except Exception as e:
            check(fn.__name__ + " 未抛异常", False, repr(e))
    print("\n结果：通过 %d ｜ 失败 %d" % (len(OK), len(FAIL)))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
