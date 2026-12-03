#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""玄空飞星 · 成长档案（薄壳）

本包不实现存储逻辑。命名空间登记在
`mingli-growth/growth/namespaces.py`，读写、校验、统计全在引擎；
要复算盘面的部分在同目录 `grow_ext.py`。

用法： python grow.py record|feedback|list|show|stats|report|export|check|path
"""

import os
import sys

_SKILLS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "..", ".."))
sys.path.insert(0, os.path.join(_SKILLS, "mingli-growth"))

from growth import shell  # noqa: E402

if __name__ == "__main__":
    sys.exit(shell.main("xuankong-feixing-kaipan"))
