#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""技能入口：不装包也能跑。

为什么要这个壳
    OCR 主体拆成若干 gjocr_*.py 模块（直列于 scripts/，不再用子包——
    技能市场只收两级目录）。这里把 scripts/ 塞进 sys.path，再调真正的 main。

用法
    python gjocr_run.py --root /path/to/书库 --list
    python gjocr_run.py --book 示例书 --pages 1-20
    python gjocr_run.py --check 示例书 --learn
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# 依赖名 → pip 包名。缺哪个报哪个，不甩 traceback。
_NEED = [
    ("cv2", "opencv-python"),
    ("numpy", "numpy"),
    ("rapidocr", "rapidocr>=3.0,<4"),
    ("onnxruntime", "onnxruntime"),
]


def _check() -> bool:
    missing = []
    for mod, pkg in _NEED:
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if not missing:
        return True
    print("缺少依赖：%s" % " ".join(missing), file=sys.stderr)
    print("当前解释器：%s" % sys.executable, file=sys.stderr)
    print("安装：\"%s\" -m pip install %s" % (sys.executable, " ".join(missing)),
          file=sys.stderr)
    print("提示：机器上可能有多个 python，装到哪个就得用哪个跑。", file=sys.stderr)
    return False


def main() -> int:
    # 校核只读 txt，不载模型。所以单独一条路：--check 不要求 OCR 依赖，
    # 机器上没有 rapidocr 也能做校核与专名表。
    if "--check" in sys.argv:
        i = sys.argv.index("--check")
        sys.argv = [sys.argv[0]] + sys.argv[i + 1:]
        from gjocr_termcheck import main as tc_main
        tc_main()
        return 0

    if not _check():
        return 2
    from gjocr_cli import main as cli_main
    cli_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
