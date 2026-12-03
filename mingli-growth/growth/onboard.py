# -*- coding: utf-8 -*-
"""mingli-growth · 新包接入（按需增量）

    python -m growth.shell onboard <pkg>            试运行，只打印要动什么
    python -m growth.shell onboard <pkg> --write    真写：登记一行 + 生成 20 行壳

为什么不做「一次给 111 个包各铺一份」——
成长档案的价值全部来自「真出过预判」。空库不是资产，是台账负担：
每个空库都要维护、要 check、要在总结里解释为什么是空的。
真正该做的顺序是：某个包第一次要记预判时，30 秒把它接进来。

本模块只做三件事，都限定在「新增」范围内：
  1. 在 namespaces.py 的 NAMESPACES 末尾追加一行（不改动任何已有行）
  2. 在 <pkg>/scripts/grow.py 写 20 行薄壳（已存在则拒绝覆盖）
  3. 跑一次 --help 验证，并打印 SKILL.md 待补的提示块

不做的事：不改旧档案、不动引擎、不批量铺、不自动改 SKILL.md。
"""

import os
import re
import subprocess
import sys

from growth import engine as E
from growth import namespaces as NS

# 常见丛书 → (中文名根, 前缀候选, 默认模板)
SERIES = {
    "ditiansui": ("滴天髓", ["DT"], "bazi-case"),
    "yuanhai": ("渊海子平", ["YH"], "bazi-case"),
    "shenfeng": ("神峰通考", ["SF"], "bazi-case"),
    "weili": ("韦千里", ["WL"], "bazi-case"),
    "yueyan": ("月岩", ["YY"], "bazi-case"),
    "luoluzi": ("禄珞子", ["LL"], "bazi-case"),
    "rtq": ("日土奇", ["RT"], "bazi-case"),
    "sanming": ("三命", ["SY"], "bazi-case"),
    "wuxing": ("五行", ["WX"], "bazi-case"),
    "ziping": ("子平", ["ZP"], "bazi-case"),
    "liangxi": ("梁氏命学", ["LX2"], "bazi-case"),
    "tieban": ("铁板神数", ["TB"], "free"),
}

SHELL_TMPL = '''# -*- coding: utf-8 -*-
"""%(label)s · 成长档案（薄壳）

实现在 mingli-growth/growth/shell.py，本文件只声明命名空间。
专业逻辑（复算盘面、分节统计）写在本目录 grow_ext.py，四个钩子见 mingli-growth/SKILL.md。
"""
import os
import sys

_SKILLS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(_SKILLS, "mingli-growth"))

from growth import shell  # noqa: E402

NS = "%(ns)s"

if __name__ == "__main__":
    sys.exit(shell.main(NS))
'''

# 包名尾段 → 中文。只收常见格名/论目，猜不到就保留原段（不硬凑）。
TAIL_CN = {
    "cai-ge": "财格", "sha-ge": "杀格", "qisha-ge": "七杀格",
    "yin-ge": "印格", "shangguan-ge": "伤官格", "zhengguan-ge": "正官格",
    "lu-ren-ge": "禄刃格", "za-ge": "杂格", "waige": "外格",
    "nvming": "女命", "shensha": "神煞", "nayin": "纳音", "dayun": "大运",
    "liuqin": "六亲", "xingqing": "性情", "jibing": "疾病", "shuaiwang": "衰旺",
    "tiyong": "体用", "yuanliu": "源流", "he-zhi": "合制", "qingzhuo": "清浊",
    "suiyun": "岁运", "duanshi": "断时", "kanning": "看命", "biange": "变格",
    "shishang": "食伤", "zonggang": "总纲",
    "ganshen": "干神", "jishen": "吉神", "xiongshen": "凶神", "sanyuan": "三元",
    "mingli": "命理", "jiankang": "健康", "ming": "命", "ri-shi": "日时",
    "hanshou": "寒守", "guibao": "归宝", "yichi": "逸迟", "zhiye": "职业",
    "xiangfa": "象法", "zhongji": "终吉", "shizhan": "实战",
    "yuanliu-tongguan": "源流通贯", "hanluan-zaoshi": "寒暖燥湿",
    "shuaiwang-diaodao": "衰旺颠倒", "jiugong": "九宫",
    "luma-caigui": "禄马财贵", "gugua": "孤寡", "yunxian-qifa": "运限起法",
    "liuqin-gugua": "六亲孤寡", "sanming": "三命", "jingji-lumingfa": "精纪禄命法",
    "tiyao": "提要", "shishen": "食神", "mingdian": "命典", "zhicheng": "之成", "shenshu": "神数",
    "quangui": "全归", "zhenquan-zong": "真诠宗", "nayin-tiyong": "纳音体用",
    "cai": "财", "qisha": "七杀", "shangguan": "伤官", "yin": "印",
    "zhengguan": "正官", "ge": "格", "waige2": "外格",
}

# 尾段里这些缩写是版本/层号，不进显示名
NOISE = {"jd", "sk", "gdc", "xlw", "sk01"}


def _label_tail(parts):
    """把 ['liuqin','gugua'] 拼成「六亲孤寡」：先试相邻两段整体，再逐段。"""
    out, i = [], 0
    while i < len(parts):
        p = parts[i]
        if p in NOISE or re.fullmatch(r"sk\d+", p):
            i += 1
            continue
        if i + 1 < len(parts) and "-".join(parts[i:i + 2]) in TAIL_CN:
            out.append(TAIL_CN["-".join(parts[i:i + 2])])
            i += 2
            continue
        out.append(TAIL_CN.get(p, p))
        i += 1
    return out


def _short(part):
    """尾段取一个字母做前缀用：已知中文词取拼音首字母，未知取首字符大写。"""
    cn = TAIL_CN.get(part, "")
    if cn:
        py = _PINYIN1.get(cn[0])
        if py:
            return py
    return part[0].upper() if part else "X"


_PINYIN1 = {
    "六": "L", "孤": "G", "禄": "L", "马": "M", "财": "C", "贵": "G",
    "三": "S", "元": "Y", "神": "S", "煞": "S", "九": "J", "宫": "G",
    "运": "Y", "限": "X", "起": "Q", "法": "F", "精": "J", "纪": "J",
    "命": "M", "财": "C", "格": "G", "杀": "S", "印": "Y", "官": "G",
    "食": "S", "伤": "S", "外": "W", "女": "N", "大": "D", "纳": "N",
    "体": "T", "用": "Y", "性": "X", "情": "Q", "疾": "J", "病": "B",
    "衰": "S", "旺": "W", "总": "Z", "纲": "G", "源": "Y", "流": "L",
    "合": "H", "制": "Z", "清": "Q", "浊": "Z", "岁": "S", "断": "D",
    "时": "S", "看": "K", "变": "B", "寒": "H", "暖": "N", "燥": "Z",
    "湿": "S", "提": "T", "要": "Y", "典": "D", "数": "S", "归": "G",
    "全": "Q", "真": "Z", "诠": "Q", "宗": "Z", "日": "R", "干": "G",
    "吉": "J", "凶": "X", "健": "J", "康": "K", "之": "Z", "成": "C",
}


def _read_title(pkg_dir):
    """从 SKILL.md 取一个像样的中文名，取不到就返回 None。"""
    fp = os.path.join(pkg_dir, "SKILL.md")
    if not os.path.exists(fp):
        return None
    try:
        with open(fp, encoding="utf-8", errors="replace") as f:
            head = f.read(4000)
    except OSError:
        return None
    m = re.search(r"^name:\s*(.+)$", head, re.M)
    if m and not m.group(1).strip().startswith(("ps-", "ziping-", pkg_dir)):
        return m.group(1).strip().strip("\"'")
    m = re.search(r"^#\s+(.+)$", head, re.M)
    if m:
        t = m.group(1).strip()
        t = re.split(r"[·｜|—–]", t)[0].strip()
        if t:
            return t
    return None


def _used_prefixes():
    return {NS.get(n)["id_prefix"] for n in NS.all_names()}


def _cn(part):
    return TAIL_CN.get(part, part)


def _pick_prefix(parts, series):
    """前缀：单段包用系列候选；多段包用「系列首字母+尾词中文字首」，都冲突再加序号。"""
    used = _used_prefixes()
    cands = list(series[1]) if series else []
    tails = [p for p in parts[1:] if p not in NOISE and not re.fullmatch(r"sk\d+", p)]
    if tails:
        head = cands[0][0] if cands else parts[0][0].upper()
        cn = _label_tail(tails)
        mid = (_PINYIN1.get(cn[-1][0]) if cn else None) or tails[-1][0].upper()
        cands.insert(0, (head + mid)[:3])
    if not cands:
        cands = ["".join(p[0].upper() for p in parts if p)[:3] or "REC"]
    for c in cands:
        if c not in used:
            return c
    base, i = cands[0], 2
    while base + str(i) in used:
        i += 1
    return base + str(i)


def guess(ns):
    """按包名猜一份登记配置。全部可被命令行覆盖。"""
    pkg_dir = os.path.join(NS.ROOT, ns)
    parts = ns.split("-")
    series = SERIES.get(parts[0])
    label = _read_title(pkg_dir) or ns
    profile = "free"
    if series:
        cname, _cands, profile = series
        tails = [t for t in _label_tail(parts[1:]) if t and t not in cname]
        label = "·".join([cname] + tails) if tails else cname
    return {"label": label, "id_prefix": _pick_prefix(parts, series),
            "profile": profile, "store": ns + "/grow"}


def diagnose(ns, cfg):
    """返回 (errors, warnings)。errors 非空即拒绝写盘。"""
    err, warn = [], []
    pkg_dir = os.path.join(NS.ROOT, ns)
    if ns in NS.NAMESPACES:
        err.append("已登记为 %r，不需要再接" % NS.get(ns)["label"])
    if ns in NS.SKIP:
        err.append("在 SKIP 里：%s" % NS.SKIP[ns])
    if not os.path.isdir(pkg_dir):
        err.append("包目录不存在：%s" % pkg_dir)
    if cfg["profile"] not in E.PROFILES:
        err.append("未知模板 %r" % cfg["profile"])
    if cfg["id_prefix"] in _used_prefixes():
        err.append("编号前缀 %r 已被占用" % cfg["id_prefix"])

    scripts = os.path.join(pkg_dir, "scripts")
    if os.path.isdir(scripts):
        shell_path = os.path.join(scripts, "grow.py")
    else:
        # 纯文档包（只有 SKILL.md + 条文）也要能接：壳不依赖包内其他脚本，
        # 建个 scripts/ 放它即可，不动包的其他结构。
        shell_path = os.path.join(scripts, "grow.py")
        warn.append("该包无 scripts/ 目录，将新建（只放 grow.py，不动其他文件）")
    if os.path.exists(shell_path):
        err.append("壳已存在：%s（不覆盖）" % shell_path)

    store = cfg["store"]
    target = NS.resolve(store)
    others = {NS.get(n)["store_abs"] for n in NS.all_names()}
    if target.rstrip("/") in {o.rstrip("/") for o in others}:
        err.append("库路径与已有包相同：%s（如要共用库，登记时写同一个 group）" % store)
    if os.path.exists(target):
        warn.append("库路径已存在（%s）：确认不是别的包留下的旧档" % target)
    warn.append("本包若只做条文核对、不出预测，登记时补 raw_verdict=True")
    return err, warn


def render_line(ns, cfg):
    """生成可直接粘进 NAMESPACES 的一行（两行排版，配合现有缩进风格）。"""
    pad = " " * (4 + len(ns) + 11)
    return ('    "%s": dict(store="%s", profile="%s",\n'
            % (ns, cfg["store"], cfg["profile"])
            + pad + 'id_prefix="%s", label="%s"),'
            % (cfg["id_prefix"], cfg["label"]))


def insert_ns(ns, cfg):
    """在 NAMESPACES 字典的 `}` 之前追加一行。只追加，不改已有行。"""
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "namespaces.py")
    with open(fp, encoding="utf-8") as f:
        src = f.read()
    if '"%s":' % ns in src or '"%s" :' % ns in src:
        raise ValueError("namespaces.py 里已有 %s" % ns)
    anchor = "\n}\n\n# 不登记"
    if anchor not in src:
        raise ValueError("找不到插入锚点（namespaces.py 的 NAMESPACES 结尾变了吗？）")
    block = ('\n    # ---------------- 新接入（onboard %s）\n' % ns
             + render_line(ns, cfg))
    out = src.replace(anchor, block + anchor, 1)
    if not os.path.exists(fp + ".bak"):
        with open(fp + ".bak", "w", encoding="utf-8") as f:
            f.write(src)
    with open(fp, "w", encoding="utf-8") as f:
        f.write(out)
    return fp


def write_shell(ns, cfg):
    pkg_dir = os.path.join(NS.ROOT, ns)
    path = os.path.join(pkg_dir, "scripts", "grow.py")
    if os.path.exists(path):
        raise ValueError("壳已存在，不覆盖：%s" % path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(SHELL_TMPL % {"label": cfg["label"], "ns": ns})
    return path


def smoke(ns):
    """跑一次 --help，确认真能用。"""
    p = subprocess.run([sys.executable, os.path.join(NS.ROOT, ns, "scripts", "grow.py"), "--help"],
                       capture_output=True, text=True, timeout=60)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def onboard_cli(argv):
    argv = list(argv)
    do_write = "--write" in argv
    argv = [a for a in argv if a != "--write"]
    opts = {}
    rest = []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv):
            opts[argv[i][2:].replace("-", "_")] = argv[i + 1]
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if not rest:
        sys.stderr.write(
            "用法：python -m growth.shell onboard <包名> [--label 名] [--prefix XX] "
            "[--profile 模板] [--store 路径] [--write]\n"
            "     不带 --write 只试运行，不动文件。\n")
        return 2
    ns = rest[0]
    cfg = guess(ns)
    cfg.update({k: v for k, v in opts.items() if k in cfg})
    err, warn = diagnose(ns, cfg)

    print("接入 %s" % ns)
    print("  显示名  %s" % cfg["label"])
    print("  前缀    %s" % cfg["id_prefix"])
    print("  模板    %s" % cfg["profile"])
    print("  档案    %s → %s" % (cfg["store"], "尚未建立（首次 record 自动建）"))
    print("  登记行  %s" % render_line(ns, cfg).replace("\n", "\n          "))
    for w in warn:
        print("  注意：%s" % w)
    for e in err:
        print("  拒绝：%s" % e)
    if err:
        return 2
    if not do_write:
        print("\n试运行。确认无误加 --write 落盘（会写 namespaces.py.bak 备份）。")
        return 0

    insert_ns(ns, cfg)
    try:
        path = write_shell(ns, cfg)
        print("\n已写壳：%s" % path)
        rc, out = smoke(ns)
        if rc != 0:
            print("冒烟失败（退出 %d）：\n%s" % (rc, out[:800]))
            return 1
        print("冒烟通过：grow.py --help 正常。")
    except ValueError as e:
        print("写壳失败：%s" % e)
        return 1

    print("""
下一步（本工具不代改）：
  1. 在 %s/SKILL.md 末尾补一段「成长档案」：
       本包已接入 mingli-growth 统一引擎，入口 scripts/grow.py，
       档案 <档案路径>。专业逻辑写 scripts/grow_ext.py。
  2. 若本包只做条文核对、不出预测 → namespaces.py 那行加 raw_verdict=True。
  3. 若同一门派的多个包共用一个库 → 各自登记时写同一个 group。
  4. 回归：python mingli-growth/tests/selftest2.py""" % ns)
    return 0
