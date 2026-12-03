# -*- coding: utf-8 -*-
"""玄空飞星 · 成长档案业务钩子

record 要起盘取九宫山向快照（事后可逐宫对拍）。存储与纪律在 mingli-growth。
档案位置在 `~/.workbuddy/skill-data/xuankong-feixing-kaipan`，故意不放在技能目录里
——技能升级会整目录替换，宅档不能跟着没。
"""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V1 = os.path.join(HERE, "archive", "grow_v1.py")
TI_MODE = {"loose": "4.5°宽", "strict": "3°严", "xiagua": "强制下卦", "tigua": "强制替卦"}


def _xo():
    sys.path.insert(0, HERE)
    import xuankong as X
    return X


def _v1():
    if not os.path.exists(V1):
        raise ValueError("归档脚本缺失：%s" % V1)
    spec = importlib.util.spec_from_file_location("xk_v1", V1)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _one(v, default=None):
    if isinstance(v, list):
        v = v[-1] if v else default
    return v if v not in (None, "") else default


def build(opts, ctx):
    X = _xo()
    V = _v1()
    zuo = _one(opts.get("zuo"))
    du = opts.get("du")
    du = float(du) if du not in (None, "") else None
    jian = opts.get("jian") in (True, "1", "true", "True")
    if du is not None and not zuo:
        shan, off, jian0, _ = X.shan_by_degree(du)
        zuo = X.opposite(shan) if opts.get("du_is_xiang") in (True, "1", "true") else shan
        if opts.get("jian") in (None, ""):
            jian = bool(jian0)
    if not zuo:
        raise ValueError("必须给 --zuo（坐山）或 --du（度数）")
    yun = _one(opts.get("yun"))
    try:
        yun = int(yun)
    except (TypeError, ValueError):
        raise ValueError("--yun 必须是 1-9")
    if not 1 <= yun <= 9:
        raise ValueError("--yun 必须是 1-9")

    pan = X.build_pan(zuo, yun, jian=jian)
    cells = pan["cells"]
    snapshot = {str(g): "%d/%d" % (cells[str(g)]["shan"], cells[str(g)]["xiang"])
                for g in range(1, 10)}
    items = V.parse_items(opts.get("item"), opts.get("level"))
    ti = _one(opts.get("ti_mode")) or ("tigua" if jian else "loose")
    year = _one(opts.get("year"))
    return {
        "kind": "case",
        "when": _one(opts.get("when"), ""),
        "zuo": zuo,
        "xiang": pan["xiang"],
        "du": du,
        "du_is_xiang": opts.get("du_is_xiang") in (True, "1", "true"),
        "yun": yun,
        "jian": bool(jian),
        "ti_mode": ti,
        "year": int(year) if str(year).isdigit() else year,
        "pattern": pan["pattern"]["key"],
        "cells": snapshot,
        "items": items,
        "note": _one(opts.get("note"), ""),
        "version": "沈氏通行法·替卦%s／年月顺飞" % TI_MODE.get(ti, "4.5°宽"),
        "domain": items[0]["item"] if items else "起盘",
    }


def subcommands():
    return {"index": _index, "case-check": _case_check}


def _case_check(argv, ctx):
    """校验实案回填结构；计分样本为 0 时如实报 0，不编造应验数据。"""
    sys.path.insert(0, HERE)
    import check_cases
    return check_cases.main(argv, ctx["ns"]["store_abs"])


def _index(argv, ctx):
    """派生的宅档总表由归档脚本生成（只读数据，覆盖写派生视图）。"""
    import subprocess
    if not os.path.exists(V1):
        sys.stderr.write("归档脚本缺失：%s\n" % V1)
        return 2
    ns = ctx["ns"]
    store = ns["store_abs"]
    d = store if not store.endswith(".jsonl") else os.path.dirname(store)
    return subprocess.call([sys.executable, V1, "index", "--dir", d] + list(argv))
