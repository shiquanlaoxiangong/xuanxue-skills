---
name: mingli-growth
description: 成长档案唯一引擎（不是断法技能）。凡需要「记录一条预判／案例」「回填应验结果」「按领域或科目算命中率」「体检某包档案是否符合纪律」时使用。32 个技能包的 grow.py 都是薄壳，只声明命名空间、调本引擎；一条数据一行 JSON，append-only，判决只追加 feedback，永不改写原行。支持分条判读（一条命例挂多科目反馈）、跨包聚合、原词分布（文献裁决类不算应验率）、全机档案体检。触发词：成长档案、成长功能、记录预判、回填应验、命中率、档案体检、grow。
version: "1.2.0"
agent_created: true
---

# 成长档案引擎（mingli-growth）

> **一句话**：全机 26 个包共用这一份存储层。包内 `grow.py` 只剩命名空间与一句调用。
> **不做的事**：不判断命理对错。它只保证「记下来的东西合规、可统计、改不回去」。

---

## 一、它治什么

| 病 | 后果 | 引擎怎么做 |
|---|---|---|
| 26 份 grow.py、20 个不同实现、9 700 行 | 同一次统计口径不同，跨包算不出总命中率 | 一份引擎，字段模板可声明 |
| 反馈「原位改写该行」 | 事前预测与事后追认分不开 | 原行永不改写，改判追加 feedback 行 |
| `domain` 写成「婚姻\|居住」 | 一条预判跨两个领域，对错都能自圆 | 判 `invalid`，立规日前的旧账只告警 |
| 一条命例挂 25 个判断点 | 按盘统计会把 25 条压成 1 条，分节命中率消失 | 分条判读（`units`），按科目/判断点统计 |
| 条文核查记「一致／冲突／修正」 | 硬套应验率会造出假数字 | `raw_verdict`：只出分布，不折算 |

## 二、包内只剩什么（批 4 定案，2026-11-18）

```python
# <pkg>/scripts/grow.py  —— 全机 26 个都长这样，26 行以内
import os, sys
_SKILLS = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(_SKILLS, "mingli-growth"))
from growth import shell
if __name__ == "__main__":
    sys.exit(shell.main("<命名空间>"))
```

命名空间登记在本包 `growth/namespaces.py`（唯一真源）。专业逻辑放 `<pkg>/scripts/grow_ext.py`，
只允许四个钩子：

| 钩子 | 干什么 | 哪些包用了 |
|---|---|---|
| `build(opts, ctx)` | 造一条记录（复算盘面、归一别名、校验本包词表） | 奇门、玄空、紫微、子平梁、梁湘润、三命通会、命学三家、六爻、字由乾坤、盲派 |
| `units(rows, vmap)` | 定义「什么叫一个可判读单元」 | 梁湘润（盘×判断点） |
| `stats_extra(rows, ctx)` / `report_extra` | 专业统计附加段 | 梁湘润（十项分档）、三命通会（五栏置信） |
| `subcommands()` | 专业子命令，原样转发归档脚本 | `verify` / `check-pan` / `index` / `quiz` / `triage` |

原实现全部保留为 `<pkg>/scripts/archive/grow_v1.py`，**只做口径对照，不再写盘**。

## 三、调用

```bash
PY="python"
G="$PY ~/.workbuddy/skills/mingli-growth/growth/shell.py"

"$PY" <pkg>/scripts/grow.py record   --data '{...}'            # 或 --file / --stdin
"$PY" <pkg>/scripts/grow.py record   --domain 婚姻 --claim "癸未年动住处" --target-year 2003
"$PY" <pkg>/scripts/grow.py feedback --id P-2003-婚姻-003 --verdict 应验 --note "确实搬家"
"$PY" <pkg>/scripts/grow.py list     [--limit N] [--domain D] [--verdict V]
"$PY" <pkg>/scripts/grow.py stats    [--by domain|item|method|entry|section]
"$PY" <pkg>/scripts/grow.py report   [--out 报告.md] [--by 字段]
"$PY" <pkg>/scripts/grow.py check    [--all]
"$PY" <pkg>/scripts/grow.py path
"$G" <命名空间> stats                # 不装薄壳也能直接调
```

**透传**：`record` / `feedback` 里任何未识别的 `--键 值` 都会进记录（`-` 转 `_`），
同一个键出现两次收成列表。所以各包原有参数（`--pan` `--ju` `--finding` `--side`…）不用在引擎里逐一登记。
`--result` 是 `--verdict` 的别名，`--skill` 是 `--pkg` 的别名。

退出码：`0` 正常 ｜ `2` 输入非法或被拒 ｜ `4` 体检发现 invalid。

## 四、分条判读（最容易算错的地方）

| 库形态 | 一个统计样本是什么 | 例子 |
|---|---|---|
| 反馈不带 `item` | 一条记录 | 梅花卦例、「该命 2029 成婚」 |
| 反馈带 `item`（独立行或行内数组） | **一条反馈** | 紫微 195 条科目级反馈；命学三家 findings |
| 包自定义 `units()` | 包说算几条 | 梁湘润：一盘 25 个判断点 |

不带 `item` 时按记录统计；带了就逐条算。**同一记录同一科目下的多条反馈不合并**——
紫微真题是「题26A／题27B」逐题记，合并会把 195 条压成 101 条，命中率立刻失真（实测 35.8% 变 35.1%）。

`stats` 的默认分组自动选：有分条反馈就按科目，否则按领域。

## 五、判定词表

| 落库值 | 显示 | 计分 |
|---|---|---|
| `hit` | 应验 | 分子 1 |
| `partial` | 部分应验 | 分子 0.5 |
| `miss` | 不应验 | 分母 |
| `pending` | 未验／未到 | 不计 |
| `void` | 作废／存疑／不计分 | 不计 |

旧写法自动归一：`invalid`→void、`future`→pending、`excluded`→void、`作废`→void。
包级词表写在命名空间的 `verdict_map`（如梁湘润「符→hit、偏→miss、说不清→void」）。

## 六、校验规则（会被拦下的写法）

| 代号 | 触发条件 | 级别 |
|---|---|---|
| `MISSING` | 缺 `id`／`domain`／`claim`／feedback 的 `ref` | invalid |
| `NO_CONCLUSION` | 案例无 `duan`／`claim`／`delivered` | invalid |
| `CROSS_DOMAIN` | `domain` 含 `\|、/，+`（立规日 2026-11-16 之后） | invalid |
| `CROSS_DOMAIN_LEGACY` | 同上但写于立规日前 | warn |
| `DUP_ID` | 同库 id 重复 | invalid |
| `BAD_VERDICT` | 判定值不在词表且无别名 | invalid |
| `NO_WINDOW` | 无任何可核查窗口 | warn |
| `NO_BASIS` | 缺判据 | warn |
| `NO_PLATE` | 命例无盘面字段 | warn |

`invalid` 只拦新写入；对旧库只报告，不倒填罪名。

## 七、回归

```bash
"$PY" ~/.workbuddy/skills/mingli-growth/tests/selftest.py    # 11 项：引擎核心
"$PY" ~/.workbuddy/skills/mingli-growth/tests/selftest2.py   # 24 项：命名空间/分条/薄壳纪律
```

selftest2 覆盖：26 个命名空间可解析、薄壳 ≤30 行且只调 `shell.main`、26 个包 `--help` 退出 0、
同案同科两条反馈不合并、`case` 字段引用、行内 feedback 数组、原词分布、id 前缀与重号拒绝、
反馈附加字段、本包词表、梅花六库聚合、各包 SKILL.md 已标注收敛。

改 `growth/*.py` 后两个都要全绿。

## 八、迁移状态（2026-11-18）

- 已收敛 32 个包：梅花 6、子平八格 8、五行大义、梁湘润、盲派、三命通会、子平梁、字由乾坤、
  六爻、奇门、紫微、玄空、汉字五行、命学三家、禄珞子 5、五行精纪禄命法。
- 未纳入：见 `growth/namespaces.py` 的 `SKIP`——`mingli-dangan`（档案机检）、`mingli-lifa`（历法底座）、
  `mingxue-chuchu`（出处闸门）、`mingxue-gujiku`／`mingxue-zhendian`／`mingxue-zonggang`（文献校勘类）、
  `mingli-soushu`／`panshu-soushu`（书目）、`mingli-tuxiang`（图像）。理由写在代码里，
  `onboard` 会自动拒绝，不用每次重新判断。
- 旧台账一行没改。判定折算在读取时做（`_embedded`），所以旧库直接可读、可统计、可体检。
- 两处口径差异是**发现的问题**，不是引擎算错：
  ① 紫微有 1 条反馈的 `case` 字段指向不存在的案例（`20261109-1716-shiquan-1955XM男`），
  引擎把它单列为未验；② 命学三家有 2 组 findings 从未回填，引擎计入未验，原脚本不计。

## 九、按需接入新包（`onboard`）

**不批量铺壳。** 成长档案的价值全部来自「真出过预判」——空库不是资产，是台账负担。
所以顺序是：某个包第一次要记预判时，30 秒把它接进来。

```bash
cd ~/.workbuddy/skills/mingli-growth
python -m growth.shell onboard <包名>            # 试运行：只打印要动什么
python -m growth.shell onboard <包名> --write    # 真写：登记一行 + 生成 20 行壳 + 冒烟
```

可覆盖项：`--label 显示名`、`--prefix XX`、`--profile 模板`、`--store 档案路径`。

它只做三件事，全在「新增」范围：① 在 `namespaces.py` 的 `NAMESPACES` 末尾追加一行
（首次写盘留 `.bak`）；② 在 `<包>/scripts/grow.py` 写薄壳（已存在则拒绝覆盖）；
③ 跑一次 `--help` 冒烟。**不改旧档案、不动引擎、不自动改 SKILL.md**。

判断「该不该接」的标准只有一条：**这个包会不会产出可判读的断语**。
判定类（断法、格论、神煞、六亲）要接；索引类（书目、版本校勘、文献整理）不要接。

**注意**：纯文档包（只有 SKILL.md + 条文，没有 `scripts/`）也能接——壳不依赖包内其他脚本，
`onboard` 会新建 `scripts/` 只放 `grow.py`，不动包的其他结构。

### 踩过的坑

- 同系列多个包连跑 `--write` 时，编号前缀会自动递增（`LL`→`LL2`→`LL3`），因为
  `_used_prefixes()` 只读当前磁盘状态，单次调用看不见同批次。想要指定值就显式给 `--prefix`。
- 外部旧引擎（`zipingliang/*/成长/grow.py`、`python -m wuxing_jingji grow`）写的是**另一套库**，
  与统一台账不互通。接了薄壳之后必须把 SKILL.md 里的旧调用标注「已停用」，
  否则用户照旧文档敲命令，数据写进看不见的地方。
