#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
打包 hanzi-wuxing 的市场发行版
================================
平台要求（open.workbuddy.cn/docs/skill）：zip ≤ 3MB、目录最多两层、
SKILL.md frontmatter 必填 name / display_name / display_name_en / description /
description_zh / description_en / version / author。

工作版 37MB，其中 assets/unihan 34MB 是「重建字典」才用的构建期数据，运行期不需要。
本脚本产出精简发行版：只留运行必需 + 用户会直接看的两份 HTML。

用法：  python scripts/pack_release.py
输出：  dist/hanzi-wuxing-1.0.1.zip  ＋ dist/hanzi-wuxing/（未压缩，便于检查）
"""
import os
import re
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
PKG = os.path.join(DIST, "hanzi-wuxing")
NAME = "hanzi-wuxing"
VERSION = "1.0.1"

# 只带运行必需的脚本。gen_* 是构建脚本，但也一并带上——体积小，
# 且用户改了 bushou214.py 之后需要它们重新生成文档。
SCRIPTS = [
    "chaxun.py", "hanzi_wuxing.py", "build_dict.py", "bushou214.py",
    "yifa.py", "yifa_benbao.py", "yifa_ext.py", "yunmu_analysis.py",
    "gen_bushou_md.py", "gen_html.py", "gen_yin_list.py", "grow.py",
    "gen_cover.py",
]
REFERENCES = [
    "01-五派判据.md", "02-辨伪台账.md", "03-冲突裁决与取用口径.md",
    "04-资料来源分级.md", "05-部首归行表.md", "06-韵母五音新法评估.md",
    "07-常用汉字五行属性查询.md",
]
# 不带：assets/unihan（34MB 构建期）、csv/json（与 tsv 重复，省 3.3MB）
DATA = [
    "常用汉字五行属性查询.tsv", "构建报告.md", "音法低可靠字清单.html",
]
ASSETS = ["常用汉字五行属性查询.html"]

FRONTMATTER = """---
name: hanzi-wuxing
display_name: 汉字五行属性查询
display_name_en: Chinese Character Five Elements Lookup
description: >-
  汉字五行判定与起名选字字典。用户问「某字五行属什么」「有没有属水的 8 画字」
  「这名字五行如何」「查个字」时直接当字典查，不排盘；被八字／排盘技能调用时，
  输入喜用忌神与笔画约束，输出按五行分组的候选字表。附 GB2312 全字库 6763 字的
  《常用汉字五行属性查询》，可按康熙笔画＋五行反查。给义／形／数／音／势五派判据
  与多派冲突裁决，标清每个结论的依据强弱，不给「权威唯一答案」。
description_zh: >-
  查一个汉字五行属什么，或按「康熙笔画＋五行」反查字。覆盖 6763 个常用字，
  给义／形／数／音／势五派判据与冲突裁决，每个结论都标依据强弱，不给「权威唯一答案」。
  不排盘、不算命、不取喜用神；仅供文化研究与命名参考，不构成命运预测。
description_en: >-
  Look up the Five Elements (wuxing) attribute of a Chinese character, or
  reverse-lookup characters by Kangxi stroke count plus element. Covers 6,763
  common characters, presents five competing schools with explicit conflict
  resolution, and rates the strength of every conclusion instead of pretending
  there is one authoritative answer. No horoscope casting, no fortune telling.
examples_zh:
  - "「清」这个字五行属什么？我给孩子起名想用这个字。"
  - "康熙 10 画以内、属火的字有哪些？"
  - "两个网站查「龙」，一个说属土、一个说属水，到底哪个对？"
examples_en:
  - "What Five Element does the character 清 belong to? I want to use it in a baby name."
  - "Which Fire-element characters have 10 or fewer Kangxi strokes?"
  - "One site says 龙 is Earth, another says Water — which is right?"
version: %s
author: "石泉老闲公"
---

""" % VERSION

RELEASE_NOTE = """
> **本发行版说明（市场版，与开发版有别）**
>
> 本包不含 `assets/unihan/`（约 34MB，Unicode 官方字库，仅「重建字典」时需要）。
> 因此：① `build_dict.py` 等重建命令在本包内**跑不通**，字典以随包的
> `assets/data/常用汉字五行属性查询.tsv` 为准；② 查询**字典外**的字
> （繁体、GBK 扩展字，如 龍、玥、頡）会返回「未收录」并说明原因，不会崩。
> 需要判字典外的字，请用开发版（含 Unihan）或自行下载 Unihan 补入。
>
> 覆盖范围：GB2312 全字库 **6763 字**（一级 3755 + 二级 3008）。

"""


def _flatten(pkg):
    """把发行版里的 assets/data/ 引用压成 assets/，与扁平化后的实际位置一致。"""
    subs = [('"assets", "data", ', '"assets", '),
            ('"assets/data/', '"assets/'),
            ('assets/data/', 'assets/')]
    targets = []
    for base, _d, files in os.walk(pkg):
        for fn in files:
            if fn.endswith((".py", ".md")) or fn == "SKILL.md":
                targets.append(os.path.join(base, fn))
    changed = 0
    for t in targets:
        with open(t, encoding="utf-8") as f:
            txt = f.read()
        new = txt
        for a, b in subs:
            new = new.replace(a, b)
        if new != txt:
            with open(t, "w", encoding="utf-8", newline="\n") as f:
                f.write(new)
            changed += 1
    print(f"  路径扁平化：改写 {changed} 个文件")


def main():
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    os.makedirs(os.path.join(PKG, "scripts"))
    os.makedirs(os.path.join(PKG, "references"))
    os.makedirs(os.path.join(PKG, "assets"))

    # ---- SKILL.md：换 frontmatter，正文加发行版说明
    with open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8") as f:
        body = f.read()
    body = re.sub(r"^---\n.*?\n---\n", "", body, count=1, flags=re.S)
    # 把发行版说明插在标题之后、目录之前
    anchor = "**怎么用这份文件**"
    body = body.replace(anchor, RELEASE_NOTE.strip() + "\n\n" + anchor, 1)
    with open(os.path.join(PKG, "SKILL.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(FRONTMATTER + body)

    # ---- 脚本：去掉 __pycache__ 与 .bak
    for s in SCRIPTS:
        src = os.path.join(ROOT, "scripts", s)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(PKG, "scripts", s))
        else:
            print(f"  ! 缺脚本 {s}")

    # ---- 参考文档
    for r in REFERENCES:
        src = os.path.join(ROOT, "references", r)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(PKG, "references", r))
        else:
            print(f"  ! 缺参考 {r}")

    # ---- 数据
    for d in DATA:
        src = os.path.join(ROOT, "assets", "data", d)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(PKG, "assets", d))
        else:
            print(f"  ! 缺数据 {d}")
    for a in ASSETS:
        src = os.path.join(ROOT, "assets", a)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(PKG, "assets", a))
        else:
            print(f"  ! 缺资源 {a}")

    # ---- 目录扁平化：平台要求目录最多两层，assets/data/ 是第三层。
    # 工作版保持 assets/data/ 不动，只改发行版副本里的路径引用。
    _flatten(PKG)

    # ---- 数据来源与许可声明（Unicode 数据未随包，但 tsv 由它派生）
    with open(os.path.join(PKG, "DATA-SOURCES.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("""# 数据来源与许可

| 数据 | 来源 | 许可 | 是否随包 |
|---|---|---|---|
| 笔画／部首／读音 | Unihan Database（Unicode 18.0，unicode.org） | Unicode License v3（允许再分发与商用，需保留版权声明） | 否（派生结果随包） |
| 收字范围 | GB2312 全字库 6763 字 | 无著作权限制 | 是（派生表） |
| 部首归行、五派判据 | 本包自建，逐条注明出处 | 随本包 | 是 |
| 古籍引文（《说文》《素问》《尚书大传》等） | 公有领域 | 公有领域 | 是 |

本包**不再分发** Unihan 原始数据文件，只分发由其派生的笔画／部首／读音字段。
`assets/data/常用汉字五行属性查询.tsv` 中的数值可用 Unihan 复算，复算方法见
`references/07`。

## 免责声明

汉字五行不存在可证伪的客观标准，本包提供的是一套**口径明确、可复现、可追溯**的
判定规则及其结果，不是「客观事实」，也不构成命运预测、医疗、法律或投资建议。
同一字在别的体系里结论不同属正常现象，详见 `references/03`。
""")

    # ---- 打包
    zip_path = os.path.join(DIST, f"{NAME}-{VERSION}.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, _dirs, files in os.walk(PKG):
            for fn in files:
                full = os.path.join(base, fn)
                rel = os.path.relpath(full, DIST)
                z.write(full, rel)

    def sz(p):
        return os.path.getsize(p) / 1024 / 1024

    total = sum(os.path.getsize(os.path.join(b, f))
                for b, _, fs in os.walk(PKG) for f in fs)
    # 合规闸门：市场包内不许出现任何打赏/收款痕迹。
    # 2026-10-26 决定——平台变现只有买断/订阅，无「自愿打赏」品类，内嵌个人收款码
    # 有被判「绕过平台支付渠道」的风险，故市场版一律不带。这里做三道断言：
    #   ① HTML 里不得有 dz-fab 入口；② 不得有 donation 模块文件；③ 不得有收款码图片。
    html_path = os.path.join(PKG, "assets", "常用汉字五行属性查询.html")
    bad = []
    if os.path.exists(html_path):
        with open(html_path, encoding="utf-8") as f:
            head = f.read()
        if 'class="dz-fab"' in head:
            bad.append("HTML 内嵌了打赏入口")
    for base, _d, files in os.walk(PKG):
        for fn in files:
            if "donate" in fn.lower():
                bad.append(f"发行包里混入 {fn}")
            if "收款码" in fn or fn.lower().startswith("qr-"):
                bad.append(f"发行包里混入收款码 {fn}")
    if bad:
        print("  ✗ 合规检查未通过：")
        for b in bad:
            print(f"    · {b}")
        print("    市场版必须无打赏。删掉 assets/收款码-*.png 与 scripts/donate_opt.py 后重跑。")
        raise SystemExit(1)
    print("  · 打赏／收款组件：未包含（合规要求，dist 包内零痕迹）")

    # ---- frontmatter 闸门（2026-10-27 增，因平台上传实测报错）
    # 平台校验：examples_zh / examples_en 各最多 3 条，且两者数量必须相等。
    # 原稿 5 中 3 英，上传直接「解析失败」。此处做成机检，避免下次重犯。
    with open(os.path.join(PKG, "SKILL.md"), encoding="utf-8") as f:
        skill_txt = f.read()
    fm = ""
    if skill_txt.startswith("---\n"):
        parts = skill_txt.split("---\n")
        if len(parts) >= 3:
            fm = parts[1]

    def _count_list(field):
        """数某个列表型字段占了几行（以 '  - ' 开头），无该字段返回 None。"""
        if (field + ":") not in fm:
            return None
        seg = fm.split(field + ":", 1)[1]
        lines, started = [], False
        for ln in seg.splitlines()[1:]:
            if not ln.strip():
                started = True
                continue
            if not ln.startswith((" ", "\t")):
                break
            lines.append(ln)
            started = True
        return sum(1 for ln in lines if ln.strip().startswith("- "))

    z_n = _count_list("examples_zh")
    e_n = _count_list("examples_en")
    problems = []
    if z_n is not None and z_n > 3:
        problems.append(f"examples_zh 有 {z_n} 条，平台上限 3 条")
    if e_n is not None and e_n > 3:
        problems.append(f"examples_en 有 {e_n} 条，平台上限 3 条")
    if z_n != e_n:
        problems.append(f"examples_zh({z_n}) 与 examples_en({e_n}) 数量必须一致")
    for req in ("name", "display_name", "display_name_en", "description",
                "description_zh", "description_en", "version", "author"):
        if not re.search(rf"^{req}:", fm, re.M):
            problems.append(f"缺必填字段 {req}")
    if problems:
        print("  ✗ frontmatter 校验未通过（平台会判「解析失败」）：")
        for p in problems:
            print(f"    · {p}")
        print("    改 scripts/pack_release.py 的 FRONTMATTER 后重跑本脚本。")
        raise SystemExit(1)
    print(f"  · frontmatter：示例 zh={z_n} en={e_n}（≤3 且等量），必填字段齐全")

    print(f"未压缩 {total/1024/1024:.2f} MB ／ 压缩后 {sz(zip_path):.2f} MB")
    print(f"→ {zip_path}")
    lim = 3.0
    print(f"平台限值 {lim} MB：{'✓ 通过' if sz(zip_path) <= lim else '✗ 超限'}")


if __name__ == "__main__":
    main()
