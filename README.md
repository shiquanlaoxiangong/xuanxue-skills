# 术数技能包 · Chinese Metaphysics Skills

> **English** — Reproducible Chinese metaphysics skill packs for AI agents. Each pack ships a **sourced judgement base plus runnable scripts** — not a prompt that merely talks well.
>
> Ask *"what element is this character"* and you get the verdicts of five schools (semantic / structural / numerical / phonetic / positional), each with its own failure boundary, plus the arbitration rule used when they disagree. Ask *"sitting 子 facing 午, moved in 2024, cast my chart"* and the bundled script renders the nine-palace flying-star chart, judges whether the sitting and facing stars are auspicious, and overlays the result on your floor plan. Every conclusion carries a source; what cannot be sourced is marked `待考` (unverified).
>
> Four packs today: **`hanzi-wuxing`** — 6763 characters, Kangxi stroke counts, Five Elements across five schools; **`xuankong-feixing-kaipan`** — Xuan Kong flying-star charts (Three Cycles, Nine Periods), pattern judgement, floor-plan overlay; **`heluo-lishu`** — Heluo Lishu / Zhenshu charting (prenatal and postnatal hexagram, Yuantang line, yearly and monthly hexagrams, the two-number section test, chemical-element judgement); and **`guji-ocr`** — vertical classical Chinese OCR for woodblock, lithograph and photographed pages, laying out columns by page geometry, reading character by character with confidence scores, and adding a punctuation layer. **`mingli-growth`** is the shared growth-log engine they all depend on: install it alongside them or `grow.py` fails with ImportError.
>
> Documentation is in Chinese. Code, data formats and script CLIs stand on their own — the three verification commands under *怎么装* are enough to check an install. Python 3.10+, standard library only. MIT licensed.

给 AI Agent 用的中国传统术数技能包。每个包是一套**可回源的判据库 + 可执行的排盘脚本**，不是一个只会说漂亮话的算命提示词。

> **这是个什么东西：** 你说「子山午向，2024 年入住，帮我排玄空盘」，Agent 调包内脚本排出九宫飞星、判旺山旺向、叠到你的户型图上。你说「这个字五行属什么」，它给你五派（义／形／数／音／势）的判定与边界，并在多派冲突时告诉你冲突在哪、按什么口径裁的。结论都带得出处，出不了的标「待考」。

## 包含什么

| 包 | 干什么 | 体量 |
|---|---|---|
| `hanzi-wuxing`<br>汉字五行 | 汉字五行判定与起名选字。6763 个常用字的康熙笔画＋五行反查，五派判据的边界与冲突裁决，附流传错误的辨伪台账 | 7.3 MB |
| `xuankong-feixing-kaipan`<br>玄空飞星 | 按坐向排三元九运飞星盘，判旺山旺向／双星会向／上山下水，九宫叠加到户型图上，出流年流月与各方布局建议 | 0.8 MB |
| `heluo-lishu`<br>河洛理数 | 报四柱排先天卦、定元堂、出后天卦，查流年月卦全表，判二数合节与化工，附两书异同考与五步断法。**断语原文（388 格诗断、384 爻邵注）因版权未随包**，见该包 `SKILL.md` 首段 | 0.7 MB |
| `guji-ocr`<br>古籍竖排 OCR | 竖排繁体古籍（刻本、石印、排印、手机翻拍）的 OCR、校核、排版与断句标点。按版面几何定列、字格周期切字、逐字拼行识别，产出带字级置信度的逐列文本、疑字清单与按书专名表归正 | 0.3 MB |
| `mingli-growth`<br>成长引擎 | 上面三个包共用的成长档案引擎。**不是独立技能，是依赖**，必须与各包同级 | 0.1 MB |

三个技能包的「成长」模块都 `sys.path` 到同级目录下的 `mingli-growth`。少这一个，`grow.py` 直接 ImportError。所以装的时候**必须四个一起放**。`guji-ocr` 不依赖 `mingli-growth`，可单独装。它另有独立仓库 [shiquanlaoxiangong/guji-ocr](https://github.com/shiquanlaoxiangong/guji-ocr)（独立主页与发布点，本仓内保留一份同内容副本）。

## 怎么装

放到 WorkBuddy 的技能目录，四个包平铺：

```bash
# macOS / Linux
git clone https://github.com/shiquanlaoxiangong/xuanxue-skills.git /tmp/xuanxue
cp -r /tmp/xuanxue/hanzi-wuxing \
      /tmp/xuanxue/xuankong-feixing-kaipan \
      /tmp/xuanxue/heluo-lishu \
      /tmp/xuanxue/mingli-growth \
      /tmp/xuanxue/guji-ocr \
      ~/.workbuddy/skills/
```

```powershell
# Windows PowerShell
git clone https://github.com/shiquanlaoxiangong/xuanxue-skills.git $env:TEMP\xuanxue
Copy-Item $env:TEMP\xuanxue\hanzi-wuxing,$env:TEMP\xuanxue\xuankong-feixing-kaipan,`
          $env:TEMP\xuanxue\heluo-lishu,$env:TEMP\xuanxue\mingli-growth,`
          $env:TEMP\xuanxue\guji-ocr `
          -Destination $env:USERPROFILE\.workbuddy\skills -Recurse
```

装完在同一会话里就能被识别，不用重启。想只用某一个包，也要把 `mingli-growth` 一起放进去。

**依赖**：Python 3.10+，几乎全标准库。只有 `hanzi-wuxing/scripts/gen_cover.py`（生成封面图）需要 `Pillow`，不用可以不管。`guji-ocr` 例外：OCR 需按包内 `requirements.txt` 装 `rapidocr`、`onnxruntime`、`opencv-python`、`numpy`（处理 PDF 还需 `pymupdf`），标点层的可选依赖见 `requirements-punc.txt`。

**校验安装**：

```bash
python hanzi-wuxing/scripts/chaxun.py 江
python xuankong-feixing-kaipan/scripts/kaipan.py --zuo 子 --yun 9 --year 2026 --out 我家.html
python heluo-lishu/scripts/panqi.py 甲寅 甲戌 己卯 壬申 --sex 男 --hour 申
python guji-ocr/scripts/gjocr_run.py --help
```

四条都出结果，就是装对了。第三条应打出「先天卦 渐／元堂 六四／后天卦 大畜」。

## 每个包长什么样

```
<包名>/
├── SKILL.md          # 给 Agent 读的说明书：什么时候用、怎么用、边界在哪
├── scripts/          # 可执行脚本，命令行直接跑
├── references/       # 判据库：方法论文档、分歧记录、校验记录
├── data/ assets/     # 规则表、字库等结构化数据（各包取名不一）
└── 成长/              # 成长档案的说明：记什么字段、怎么判应验。数据本身不在这里，见下
```

各包结构不完全一致，以包内 `SKILL.md` 为准。

**成长档案不随包走。** 案例库、预判台账、反馈记录是每台机器的私有资产，写在 `~/.workbuddy/skill-data/<包名>/`，首次运行 `grow.py` 自动建。这样包升级整目录替换时不会把你的案例一起删掉。

## 三条设计上的取舍

**一、不给「唯一正确答案」。** 汉字五行的义／形／数／音／势五派本来就会打架，硬合成一个数就是编。所以给五派各自的值、各自的失效边界，多派冲突时写明按什么口径裁。玄空的 3°–4.5° 段同理：分歧留在明面上，不替你选。

**二、结论必须能回到哪本书哪一卷。** 回不去的标「待考」，不当结论用。所以包里 `references/` 的体积常常比 `scripts/` 大。

**三、成长档案只追加、不覆写。** 判错了就追加一条「改判」，历史留着。事后挑一句像的话说「应了」，等于造数。

## 来源与版权

- 古籍底本为**四库全书本**等公有领域文本，经维基文库转录、[Kanripo 汉籍リポジトリ](https://www.kanripo.org/) 文渊阁四库本比对校勘。Kanripo 的文字带叶行信息（如 `[003-1a]`），引用时可定位到叶。
- 河洛理数的底本为明代刻本，国立公文书馆内阁文库本（305-0271，CC0）影印；《河洛理数》七卷本**四库未收**（入存目的二卷本《河洛真数》另是一书），故无公有领域电子底本可取，只能对影印过录。
- 汉字五行的字库基于 GB2312 全字库（6763 字）自建；笔画参照康熙字典口径，不采用《现代汉语词典》简体笔画。
- `assets/unihan/` 已从本仓移出。Unicode Han Database 可自行从 [unicode.org](https://www.unicode.org/Public/UCD/latest/ucd/Unihan.zip) 下载。
- 本仓**不含任何真实命主的出生数据**。示例命造均为合成数据。
- 凡涉及现代点校整理本的文字，一律不随包分发。河洛的考据篇会引用古籍原文做对校，引用的是明刻本公有领域文本；所据现代排印整理本的**正文主体**（诗断、邵注、录文）不在本仓内。

代码与判据整理以 MIT 许可发布，见 [LICENSE](LICENSE)。

## 说清楚一件事

术数是传统文化的研究对象，不是科学。这几个包做的是**把某一派的算法写清楚、把分歧标出来、把结论标上可靠度**，让人能自己复核。它不预测你的命运，也不该被当成决策依据。信不信、信到什么程度，是你的事。

## 还会有什么

- **河洛理数的断语正文**未随包：卷六五部参评格 388 条诗断、64 卦邵注与 384 条爻下邵曰，系据现代排印整理本录入。包内给的是排盘、起例、流年月卦全表与断法框架；断语须自备原书，`ge.py` 会打印自建库的格式。
- **七政四余**（果老星宗一系）在整理中，还没到能发的程度。
- 玄空只做阳宅飞星，不做八宅、三合、形势峦头、择日、阴宅。
- 汉字五行只判字、不排盘、不取喜用神。
- 河洛只做理数与真数两书，不含紫微、子平。

各包的成长档案都是空的，没有准确率可言。谁跑谁知道。
