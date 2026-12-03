# -*- coding: utf-8 -*-
"""河洛理数 · 成长档案（薄壳）

实现在 mingli-growth/growth/shell.py，本文件只声明命名空间。
原有独立实现已归档到 archive/grow_v1.py，只做口径对照，不再写盘。
旧库 data/growth.jsonl 一行未改。
"""
import os
import sys

_SKILLS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(_SKILLS, "mingli-growth"))

from growth import shell  # noqa: E402

NS = "heluo-lishu"

if __name__ == "__main__":
    sys.exit(shell.main(NS))
