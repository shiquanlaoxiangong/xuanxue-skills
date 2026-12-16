# -*- coding: utf-8 -*-
"""路径配置：书库根目录、专名表目录、缓存目录，全部从这里取。

为什么单列一个模块
    原先「文献库」的绝对路径硬编码在 cli/names/termcheck 里共 6 处。工具一旦
    离开这台机器就全废。所有外部目录必须有一个入口，改口径只改这里。

书库根目录优先级
    1. 显式参数（CLI --root / 调用方传入）
    2. 环境变量 GJOCR_LIB
    3. 当前工作目录

专名表目录
    1. 环境变量 GJOCR_NAMES（把自己的表放书库里，重装技能不丢）
    2. 脚本目录下 names/（scripts/names/）

缓存目录
    1. 环境变量 GJOCR_CACHE
    2. ~/.cache/gjocr

为什么缓存不写包内
    技能目录可能只读（安装位、容器挂载），写包内会直接崩。缓存是可重建的
    派生数据，一律放用户目录。
"""
from __future__ import annotations

import os

_ENV_LIB = ("GJOCR_LIB", "GJOCR_HOME")


def lib_root(explicit: str | None = None) -> str:
    """书库根目录：扫描 PDF / txt 的起点。"""
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    for k in _ENV_LIB:
        v = os.environ.get(k)
        if v:
            return os.path.abspath(os.path.expanduser(v))
    return os.getcwd()


def package_dir() -> str:
    """脚本目录（随包数据 terms.json 等放这里）。"""
    return os.path.dirname(os.path.abspath(__file__))


def names_dir() -> str:
    """逐书专名表目录。"""
    v = os.environ.get("GJOCR_NAMES")
    d = os.path.abspath(os.path.expanduser(v)) if v else os.path.join(package_dir(), "names")
    os.makedirs(d, exist_ok=True)
    return d


def cand_dir() -> str:
    """候选表（--learn 产出）目录。"""
    d = os.path.join(names_dir(), "_cand")
    os.makedirs(d, exist_ok=True)
    return d


def cache_dir() -> str:
    """可重建的派生数据（字频基准等）。"""
    v = os.environ.get("GJOCR_CACHE")
    d = (os.path.abspath(os.path.expanduser(v)) if v
         else os.path.join(os.path.expanduser("~"), ".cache", "gjocr"))
    os.makedirs(d, exist_ok=True)
    return d


def skip_dirs() -> tuple:
    """扫书库找 txt 时要跳过的目录：工具位、备份、标注证据。

    注意：不能跳 text/。OCR 结果就写在每本书的 text/ 里，跳了等于排除
    全部结果——这条踩过一次。
    """
    return ("_tools", "_backup", "_evidence")


def skip_for_output_scan() -> tuple:
    """扫书库找 PDF 时要额外跳过 text/（那是产物目录，没有源文件）。"""
    return skip_dirs() + (os.sep + "text", "/text")
