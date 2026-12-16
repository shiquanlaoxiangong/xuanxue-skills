---
name: guji-ocr
display_name: 古籍竖排 OCR
description: 竖排繁体古籍（刻本、石印、排印、手机翻拍）的 OCR、校核、排版与断句标点。当用户要把古籍 PDF 或照片转成文字、抱怨竖排识别串列错行、需要「哪些字要人工核」的清单、要清掉系统性错认（书名、人名一律认错）、要给古汉语文本断句加标点（模型初标→规则打磨→长缺口补标，独立成层不改原字，出厂即「机器标点，未校点」）、或要出排版读本／标点读本时使用。不走检测框分列，按版面几何定列、字格周期切字、逐字拼行识别，产出带字级置信度的 txt 与疑字清单，支持按书建专名表批量归正。Use for vertical right-to-left Chinese classical texts, woodblock print, or photographed pages where generic OCR interleaves columns; also for Chinese classical text segmentation and punctuation, typesetting, and collation.
display_name_en: Vertical Classical Chinese OCR
description_zh: 竖排繁体古籍（刻本、石印、排印、手机翻拍）的 OCR、校核、排版与断句标点一体技能。按版面几何定列、字格周期切字、逐字拼行识别，不走检测框分列；产出带字级置信度的逐列文本、疑字清单与按书专名表归正。排版层清版心页脚、分四柱行与命局大运段；断句标点独立成层、不改原字，模型初标→规则打磨→长缺口补标，出厂即「机器标点，未校点」。
description_en: OCR, collation, typesetting and punctuation for vertical traditional Chinese classics (woodblock, lithograph, movable type, phone photos). Columns are found by layout geometry and characters are cut on a grid then read line by line, avoiding detection-box errors; outputs per-column text with character-level confidence, a doubtful-character list and per-book name tables. A typesetting layer strips page-center fragments and splits chart and luck-cycle paragraphs; punctuation is a separate layer that never alters characters, shipped as machine-punctuated, unedited text.
examples_zh:
  - "把这份竖排古籍 PDF 转成文字，并标出哪些字要人工核"
  - "这本书竖排识别老是串列，帮我重跑并清掉版心页脚碎片"
  - "给这卷古汉语文本断句加标点，输出标点读本"
examples_en:
  - "OCR this vertical classical Chinese PDF and list the doubtful characters"
  - "Columns of my scan get interleaved; rerun the OCR and clean page-center fragments"
  - "Punctuate this classical Chinese text and produce a punctuated reading edition"
version: 1.0.1
author: 石泉老闲公
agent_created: true
---

# 古籍竖排 OCR

## 两条线（先看这张表）

| 线 | 步 | 脚本 | 产出 | 改不改原字 |
|---|---|---|---|---|
| A · OCR 与校核 | 1–4 | `gjocr_run.py` | 逐列 txt、疑字清单、校核结果 | 唯一认字的一层 |
| B · 排版与标点 | 5–8 | `gjocr_fmt.py` → `gjocr_segments.py` → `gjocr_punc.py` → `gjocr_refine.py` → `gjocr_gapfill.py` → `gjocr_segments.py backfill` | 排版读本、标点读本 | 不改字（只有占位与标注） |

A 线管「认对字」。B 线管「排成段、加标点」，出厂一律是**未校点本**。只用 B 线时，也要先有 A 线的 `text/<stem>.jsonl` 或至少一份分好段的排版读本。

## 为什么不用现成 OCR

通用 OCR 是「检测框 → 逐框识别 → 按坐标重排」。这条路在竖排古籍上有两个死结：

1. **检测框不可靠**。竖排密排时检测器会把两三列并成一个框，或把一列切碎。框错了，靠坐标重排必然串行。
2. **模型不认躺倒的字**。实测 PP-OCRv6 small/medium、v5 server、ch_doc v4 server 对「整列旋转 90°」的输入一律输出空串（置信度 0.0）。「转横排再识别」不通。

本技能换一条路：**版面投影定列 → 字格周期切字 → 按阅读序拼成一行 → 整行识别**。字序由几何决定，不靠模型猜。

这条路线对**页级倾斜**极敏感，所以第 3 步之外还有一道自动纠偏：实测同一页正放 561 字／均分 0.961，斜 1.0° 时相邻两列串成一行、同文率只剩 0.80，斜 1.5° 跌到 0.11。扫描本、尤其是翻拍拼合的 PDF，1°–2° 的倾斜很常见，而人眼看不出。工具会自己判、自己转正，判据见 `references/原理与实测.md`。

## 第零步：确认解释器（跳过必踩坑）

机器上往往有多个 Python，依赖只装在其中一两个里。**先探测，别假定 `python` 可用**：

```bash
for p in python python3 py; do
  "$p" -c "import rapidocr, cv2, fitz, numpy; print('OK', '$p')" 2>/dev/null && break
done
```

拿到能用的解释器后全程用它。下面示例写作 `$PY`。若全都不行：

```bash
"$PY" -m pip install -r <技能目录>/requirements.txt
```

`rapidocr` 必须 3.x——本工具用 `from rapidocr import RapidOCR, OCRVersion` 这套接口，旧的 `rapidocr-onnxruntime` 1.x 是另一套 API，装了也起不来。

## 步骤 1–4：OCR 与校核

### 1. 跑 OCR

**永远先跑 3 页小样**。一本书可能跑一小时才发现版式不支持（横排历表、表格页），先用小样验版式：

```bash
"$PY" <技能目录>/scripts/gjocr_run.py --root /path/to/书库 --book "书名" --pages 1-3
"$PY" <技能目录>/scripts/gjocr_run.py --root /path/to/书库 --list      # 看库里有什么、哪些已做过
"$PY" <技能目录>/scripts/gjocr_run.py --root /path/to/书库 --all       # 跑全部未完成的
"$PY" <技能目录>/scripts/gjocr_run.py --img "照片目录" --deskew         # 手机翻拍
```

小样的判读标准：

| 观察点 | 正常 | 不正常 |
|---|---|---|
| 均分 | ≥ 0.93 | < 0.90 说明二值化或切列有问题 |
| 疑字占比 | 5%–12% | > 20% 基本是版式不支持 |
| 列数 | 单页 8–15 列；对开双页（一拍两页）20–35 列 | 只有 1–2 列 = 切列失败 |
| 文本 | 读得通 | 明显串行、字序乱 = 版式特殊 |
| 纠偏 | 多数页无 | 若整本都在 ±1.5° 上下，说明原书整体扫歪了，属正常已修正；若同一页反复判出又判回，看 `skew_fixed` |

输出写在**源文件旁的 `text/`**，该目录必须可写：

| 文件 | 内容 |
|---|---|
| `<stem>.txt` | 每页 `[[pN]]` 开头，一列一行，行尾标可疑字序；页面有纠偏时标 `纠偏-1.55°` |
| `<stem>.jsonl` | 每页列坐标、文本、每字置信度、页级质量标记 |
| `<stem>.suspect.tsv` | 待核清单：页 / 列 / 字序 / 上下文 |
| `<stem>.report.json` | 均分、疑字占比、不支持页清单、纠偏页与角度、耗时 |
| `<stem>.margin.txt` | 版心、书耳、藏书印。认不准且不属于正文，**单独存放**，免得污染正文与字频统计 |

`txt` 行尾标注是纯 ASCII（`|c0.80|` 列均分、`|s1,5|` 第 1、5 字两尺度不一致、`|NOTE|` 双行夹注）。下游删非汉字时会被整段去掉，不会混进正文。

**中断可续跑**：每跑完一页就落盘到 `text/.parts/<指纹>/`，进程崩了或 Ctrl-C，同参数重跑只补缺页。改了参数（`--model`、`--gray-glyph` 等）会换指纹、另开缓存，不会把旧参数的页混进新结果；`--force` 清空重来。

> **重跑前先用一页验证。** 对已经跑完的书再来一次 `--force`，不是无害操作：版式极端的页可能方向判反、整页归零，事后很难发现是哪一遍坏的。做法是先 `--pages N N` 跑一页，比对字数与均分，确认没崩再整本走。另有三类书重跑后必然更差，应改用「就地删版心行」：四库本用「一」分条（条目符号会被残线污染成「二」）、大量星盘图与历表的书（判废后输出空白）、手绘框线的抄本（残线不规则）。判据与实测见 `references/原理与实测.md` 的「版心清理」一节。

### 2. 看疑字清单

```bash
cat <stem>.suspect.tsv | head -50
```

`--no-cross-check` 能快一倍，但**不再产生疑字清单**——要校对就别关。

疑字清单只覆盖「模型自己不确信」的字。**生僻字系统性误认不在里面**：模型每次都很自信地认成同一个错字（琭→璟、溯→湖），置信度很高。这类要靠下一步。

### 3. 逐书专名表（治系统性错认）

通用术语集只能收跨书共有的词。`琭→璟` 这种只在某本书里系统性发生，收进通用表会污染别的书（「湖」在别的书是真字）。所以按书建表。

```bash
"$PY" <技能目录>/scripts/gjocr_run.py --check 书名 --learn        # 出 A/B/C 候选表
"$PY" <技能目录>/scripts/gjocr_run.py --check 书名 --frame 珞□子   # 直查框架字频（□ 通配）
"$PY" <技能目录>/scripts/gjocr_run.py --check 书名 --char 珠       # 单字上下文全览
# 人工确认后写 names/书名.json
"$PY" <技能目录>/scripts/gjocr_run.py --check 书名 --dry          # 试算，报每条实际次数
"$PY" <技能目录>/scripts/gjocr_run.py --check 书名 --apply        # 落盘，自动 .bak
```

判据、四道降噪闸、单字替换的危险性、JSON 格式，全部见 `references/专名表判据.md`。**动 `--apply` 之前必读**，单字替换改错会毁正文。

### 4. 全套校核

```bash
"$PY" <技能目录>/scripts/gjocr_run.py --check 书名
```

出术语密度（每千字命中几个术语）与干支疑点。密度塌到 0 的页基本不是竖排正文（表格页、图版、乱码），别采信。干支疑点是**唯一零猜测的自动检测**：非干支字夹在干支字中间，必为误认。

## 步骤 5–8：排版与断句标点

### 5. 排版读本（可选，OCR 之后）

`gjocr_fmt.py` 把逐列文本排成可读段落。它只加标点与段界，不改一个字。

**它做什么**

- 四柱行：找出通过六十甲子校验的「年/月/日/时」串。把该串单独成行。在年、月、日之间加逗号。在句末加句号。
- 命局分析：把四柱行之后、第一个大运标之前的文字并成一段。
- 大运：遇「干支＋運中/運末」就另起一段。在段末加句号。没有这个标的（如「癸未運半」「初丁卯上人庇下」）不切，留在原段。
- 版心与页脚：不混进正文。默认列在页末。
- `--clean`：清书耳碎片与页脚行（F 书式版式）。清出的内容列在页末。
- `--simplify`：繁转简（opencc t2s，逐字映射）。

**它不做什么**

- 不做全文断句。机器没有可靠句法依据。只在大运段末与四柱行加标点。
- 不猜字。列分低于 `--min-col-score`（默认 0.60）的列换成 `〔缺·列K〕`。回原图核。
- 不纠错。系统性错认归第 3 步专名表管。

**字符对齐闸**

脚本自带一道闸。它先去掉标点、空白与 `〔…〕` 占位，再把输出正文与输入列文本逐字比对。只允许多出的改动是「四柱干支归一」（如 成→戌、已→己，归完必须是合法六十甲子）。比对不等时，脚本打印页号与首个差异位置，并以退出码 1 结束。先用小样跑，闸过了再跑整本。

```bash
# 先跑 3 页小样
"$PY" <技能目录>/scripts/gjocr_fmt.py --jsonl 书/text/书名.jsonl --pages 1-3 --clean --simplify
# 整本（--out 不给时写在 jsonl 旁 <stem>.排版读本.txt）
"$PY" <技能目录>/scripts/gjocr_fmt.py --jsonl 书/text/书名.jsonl --clean --simplify --out 排版读本.txt
# 要从 PDF 路径/书名片段找 jsonl 也可以
"$PY" <技能目录>/scripts/gjocr_fmt.py --book 书名 --out 排版读本.txt
```

实测 F 书第二辑上（800 页）：对齐闸失败 0；出四柱行 493 条，大运段 3232 条，缺列 145 处。全书 787 个命例里剩约 294 页的四柱行未认出（年月日时字样错认导致校验不过），原样留在正文段，不猜补。

### 6. 断句标点层（独立成层）

整条线五步，全在排版读本之后：

```
排版读本.txt ─split→ segments.jsonl ─初标→ punc_all.jsonl ─二轮→ refined.jsonl ─三轮→ refined3b.jsonl ─backfill→ 标点读本.txt
```

**定位**：只产「位点表」（`at` = 第几个字之后加什么标点），不回写 OCR 原文，不回写排版读本，不进断语库。出厂一律「**机器标点，未校点**」；引文以无标点原文为准。逐条口径、坑清单、定稿参数见 `references/断句标点口径.md`。

**6.1 进出接口（`gjocr_segments.py`）**

```bash
# 排版读本 → 分段 jsonl：跳过页头、空行、〔…〕占位行、四柱行；段 id S0001 起
"$PY" <技能目录>/scripts/gjocr_segments.py split --fmt 排版读本.txt --out segments.jsonl
# 标点层 jsonl → 标点读本：按段落位置回填，校验页号与原文；不符即退出 1
"$PY" <技能目录>/scripts/gjocr_segments.py backfill --fmt 排版读本.txt --punc refined3b.jsonl --out 标点读本.txt
```

实测第二辑上：拆出 4045 段（body 813、yun 3232），跳过四柱行 494；回填 4045/4045，与定稿读本逐字节一致。

**6.2 初标（`gjocr_punc.py`）**

两条输入路线：

- `--model <hf模型> --threshold <t>`：本地序列标注模型直接标。已实测 `ethanyt/guwen-punc`（GuwenBERT 加标点头，413 MB），需 torch 与 transformers，装独立 venv（`requirements-punc.txt`）。默认 0.55，**全书初标取 0.35**（0.05–0.35 同一组标点，0.40 起开始漏）。国内下载设 `HF_ENDPOINT=https://hf-mirror.com` 与 `HF_HUB_DISABLE_XET=1`；离线跑设 `HF_HUB_OFFLINE=1`。
- `--from-file ann.jsonl`：接受任何来源的带标点文本（大模型、人工，每行 `{id,punct}`）。脚本对齐成位点表，再统一过闸，不采信它改的字。

**硬闸（任何来源都过）**

- 字符对齐闸：去掉标点与空白后，输出必须与输入 `text` 逐字相同。不等即打印位置并以退出码 1 结束——改字、丢字一律拦下。实测拦下 2 处人工重抄手滑（`-`→`一`、`拾`→`格`）。
- 对齐用动态规划，不贪心。原文夹带的 ASCII 标点（OCR 噪声 `!` `?` 等）优先当原文消费，对不上才当插入标点。实测 2 段因原文带 `!` 被旧贪心误判为改字（S1764、S2148），改 DP 后通过。
- 标点集合：只收 `，。、；：？！,.;:?!`。
- 体检标记（只标记不拦）：术语内断点（按 `terms.json`）、干支对间断、一字句、超长无标点（最大缺口 >40 字，写在 `diagnostics` 里）。

```bash
# 本地模型初标（用装了 torch 的解释器）
"$VP" <技能目录>/scripts/gjocr_punc.py --segments segments.jsonl --model ethanyt/guwen-punc --threshold 0.35 --out punc_all.jsonl --render punc_all.txt
# 大模型/人工给的带标点文本，只转位点并过闸
"$PY" <技能目录>/scripts/gjocr_punc.py --segments segments.jsonl --from-file 带标点.jsonl --out x.punc.jsonl --render x.txt
```

**实测初标（F 书第二辑上，2026-12-15）**

- 样本：30 段、2918 字，取非试点页。标点由助手逐段作「参考标点」，**不是人工金标**，口径见 `references/断句标点口径.md` 第 8 节。
- 模型默认阈值 0.55：P 92.7%、R 75.6%、F1 83.3%（位置容差 ±1 字）；阈值 0.35：P 90.1%、R 87.0%、F1 88.5%（484 标）。全书初标取 0.35。
- 全书 4045 段、189597 字，CPU 4 线程约 4.5 分钟，出标 32687 个（17.2/100 字）。
- 超长无标点缺口（>25 字）：39 段、42 处、1331 字。LLM 补 39 处、加 144 标，3 处纯乱码不补。补后 >40 字缺口 0，>25 字剩 5 段（26–29 字，全是乱码缺口）。闸 4045/4045 通过。
- 合并后的每一版都要用 `gjocr_punc.py --from-file` 对全书重跑一次闸；闸失败 0 才回填读本。

**三层定稿（第二辑上 v3）**：初标 → 二轮（§7）→ 三轮（§8），最终 34357 标、18.2/100 字；缺口 ≥15 字 291→234、≥13 字 566→464；体检标记 术语内断点 19、一字句 31；闸 4045/4045 失败 0。30 段参考 F1：初标 88.5（30 段）→ 二轮 90.4（30 段）；三轮改比 27 段（n=494，剔除 3 段含版心碎片）得 91.1，同 27 段上 v2 相同——三轮收益在长段可读性，不在参考 F1。参考非人工金标，只能当估计。残余问题与定稿清单见 `references/断句标点口径.md` 第 10 节。**机器标点只是辅助阅读层，未校点。**

### 7. 二轮打磨（`gjocr_refine.py`）

在初标 jsonl 上再走一遍清洗，三件事各自可关：

```bash
"$PY" <技能目录>/scripts/gjocr_refine.py --in final.jsonl --edits 修标表.json --clean-titles --out refined.jsonl --render refined.txt
```

- **套语规则补标（默认开，`--no-rules` 关）**：模型漏断、位置几乎必在的套语边界，补一个逗号。规则五条：`干支+运中/末/半` 后、`运行初+干支` 后、`相配(?=柱)` 后、`其为人也` 后、`上人庇下` 后；1 字范围内已有标点不补。容 OCR 变体（运/運/連/连、已/巳/戊/戍、戌/成）。
- **错位修正（自动）**：`干支运，中/末/半` → 把逗号移到「中/末/半」后；`运行初，干支，` → 删「初」后的逗号。
- **修标表 `--edits`**：`{"S0123":[{"op":"del","at":5},{"op":"add","at":4,"mark":"，"},{"op":"set","at":22,"mark":"，"}]}`，`at` 为位点（第几个字后）。用于一字句、术语内断点等逐条定改，冲突会报错并返回非 0。
- **版心标题碎片清理（`--clean-titles`）**：删去夹在正文里的 `子平遗书`/`子平贵书`/`贵书`/`遗书` 等 OCR 漏网碎片，同步删碎片内及紧贴其后的标点、左移位点。删的是版心残留（与排版层 `--clean` 同类），不是改原文用字。

**实测第二辑上（2026-12-15 续，全书）**：规则补标 1490 个（yun_start 1209、yun_chu 166、xiangpei 79、shangren 33、qiren 3）；错位修正 13 处；修标表 33 段 38 操作；标题碎片清理 261 段 287 处、连带删 90 个标点。标点 32831→34198，密度 17.3→18.1/100 字；一字句段 59→31；术语内断点 16→19（真错 −2、规则跨词误报 +5）。30 段参考上规则层把 F1 从 88.5% 提到 90.4%（P 90.3 / R 90.6，yun 段 83.1→87.6）。

**验收**：`gjocr_refine.py` 退出码 0（无修标冲突）；把 refined 的逐段 `punct` 再用 `gjocr_punc.py --from-file` 跑一遍，闸失败必须为 0。

### 8. 三轮：长缺口语义补标（`gjocr_gapfill.py`）

规则层只管套语边界，模型偏保守的剩余损失集中在「一段里超过 13–15 字没有任何标点」。这层由大模型/人看上下文逐条补，仍然只动位点表。

```bash
# 1 导出任务（缺口>=TH；view 文件给上下文与缺口原文）
"$PY" <技能目录>/scripts/gjocr_gapfill.py dump --in refined.jsonl --th 15 --out tasks.jsonl --view tasks_view.txt
# 2 标好 TSV：key<TAB>带标点的缺口文本（去标点后必须与 frag 逐字相同；只能插在缺口内部）
# 3 合并（失败不写输出）：重算 flags/stats/punct
"$PY" <技能目录>/scripts/gjocr_gapfill.py merge --in refined.jsonl --tasks tasks.jsonl --ann ann.tsv --out refined3.jsonl
```

- **补标口径**：只补高置信边界。整句格局名（如「此八字乙木配合金火伤官助才之格」）本就不需断；乱码、ASCII 杂字、`〔缺·列K〕` 包围的破碎句不补。宁可漏，不在乱码上硬断。
- **实测第二辑上（2026-12-15）**：`gap>=15` 291 处/245 段，补 60 段 105 标；13–14 字缺口 277 处，补 46 段 54 标。合计 159 标/106 段；标点 34198→34357；`gap>=15` 291→234，`gap>=13` 566→464；体检标记不变（术语 19、一字句 31）；闸 4045/4045。
- **第二模型否决**（别重复试）：`raynardj/classical-chinese-punctuation-guwen-biaodian`（BERT-base，21 标签）在 30 段参考上单用 F1 76.5%（阈值 0.05–0.35），阈值 0.7 单用 87.9%；与 `guwen-punc` 合并 F1 86.7–87.9，均低于 `guwen-punc@0.35` 的 88.5%；加到规则层之上（新增 17 标只中 4）反而把 F1 从 90.4 拉到 89.7。**不并入流水线。** 另修 `gjocr_punc.py` 的 `CH2MARK`：该模型标签是全角「，。：；？！」等，原先只认半角导致出 0 标点。
- **复过闸**：合并后必须再用 `gjocr_punc.py --from-file` 跑全书，闸失败为 0 才回填读本（`gjocr_segments.py backfill …`）。
- **定稿残余（第二辑上 v3）**：一字句 31 段；术语内断点 19 段（2 处真错已修，多为乱码或跨词误报）；缺口 <13 字不补（≥10 字 1512 处，最大 29 字）；段末无 `。？！` 收尾 246 段；`运，中` 错位残余 3 处（S0149、S0181、S2052）。OCR 错字不属本层。

## 能力边界（先读这条，别让用户以为全能）

**能处理**：竖排正文、对开双页（自动切中缝）、有界栏的版面、大小字混排、稀疏目录页。

**不处理，会自动标「版式可能不受支持」**：

- 横排历表、表格页（每页几十行小字表格）
- 图版、封面、藏书印（输出的字不可信）
- 双行夹注：默认开，但**并非可靠**。列级判据（整列多数字格同一位置有贯通竖缝）＋格内判据（宽高比 >1.7 且分界线几乎无墨）两道闸挡掉了大部分误判，但密排小注仍有混行。要关用 `--no-dual`

**所有输出未经校对**。`suspect.tsv` 说的是「优先核这几个」，不是「其余都对」。引文必须回原件核。

**专名表判据的适用范围**：它靠「错字在本书没有独立用法」来判定，所以对**书名、人名**这类专名最有效（错形只落在固定框架里）。正文实词的错认（同音、义近，如勘→堪）它抓不到，仍靠人工核疑字清单。若某本书脏在正文里，这套方法会失灵——换判据，不要调阈值。

## 关键开关（都有默认值，一般不用给）

| 开关 | 默认 | 作用 |
|---|---|---|
| `--no-fix-skew` | 纠偏开 | 关掉页级微倾斜自动纠正。只在确认它帮倒忙时才关 |
| `--gray-glyph` | 二值 | 改用归一灰度图取字形。木刻断笔多时试，实测只在部分书上小胜 |
| `--no-dual` | 夹注检测开 | 关双行夹注拆分 |
| `--no-cross-check` | 双尺度比对开 | 快一倍，但不出疑字清单 |
| `--model` | `v6s` | `v6m` 更准更慢；`v5s`、`cht` 备用 |
| `--jobs` | CPU 核数一半 | 并行页数 |
| `--force-vertical` | 自动判 | 强制竖排。**排印本把命例排成横长方框**（约十列、每列三十来字）时必用：框本身是横的，`detect_direction` 按「切条细长程度」必判成横排，整页读成横向串字。实测 F 书第二辑上：不加速 2152x1510 页判横排、5 列、均分 0.811；加上后 19 列、0.911 |
| `--no-two-page` | 中缝切分开 | 关掉 `find_gutter`。**已手工切成单框的页必关**：框内列间空白会被当成装订线，十来列劈成两半。与 `--force-vertical` 配套用于「上下双框、每框一个对开」的拼版页 |

### 上下双框拼版页的预处理

有些扫描本一张图上下排两个方框，每框又是一个对开的左右两半（中间是版心书耳）。直接跑会串行：列投影按 x 定列，一列贯穿上下两带，两个命例的八字拼成同一行（实测均分 0.875、疑字 19%、20 列）。

做法：先沿行投影找中缝空白带（墨量 < 全宽 0.5%、长度 > 页高 1.2%、落在 0.22H–0.78H）把每张图切上下两页，合成一个 PDF，再用 `--force-vertical --no-two-page` 跑。切完**不要**再切左右：工具按 x 从右到左切列，正好是「右半页 → 版心 → 左半页」的阅读序。框内版心书名（四字）会被单独切成一列，须在后处理里剔掉；它常被切碎成「平遗書」「习遗書」「书名曰」等变体，按「长度 ≤7 且含 遗書/遗书」整行丢弃。

## 常见故障

| 现象 | 原因 | 处理 |
|---|---|---|
| `ModuleNotFoundError: rapidocr` | 用了没装依赖的解释器 | 回到第零步换解释器 |
| 全部输出空串、均分 0.0 | 模型档位不对，或图完全空白 | 试 `--model cht`；检查二值化结果 |
| 整页串行、列数暴增或暴跌 | 页级倾斜（已自动纠正）。仍乱说明角度判错 | 看 `report.json` 的 `skew_fixed`；用 `--no-fix-skew` 对照，确认是纠偏反而帮了倒忙 |
| 对开双页的页只剩几十字、全是碎片 | 方向曾在整张双页图上判，横条跨两页把横排特征拉爆 | 已改为半页判方向。仍乱说明中缝切偏：查 `two_page` 与两半页的列数，偏的那半会明显缺列 |
| 每页只有 1–2 列 | 切列失败：界栏太粗或页面有贯穿长线 | 查 `report.json` 的 `degraded` 页 |
| 列内字序乱 | 双行夹注混行 | 加 `--no-dual` 对照；仍乱则该页交人工 |
| 两个字的词被拆错 | 字格周期估计偏了 | 小样对比 `--pages` 单页重跑 |
| 木刻笔画细、常断笔 | 二值化把笔画打断了 | 试 `--gray-glyph`（用归一灰度取字形）。实测只在部分书上小胜，不是万能开关 |
| 中文路径报错 | Windows 控制台编码 | 命令前加 `set PYTHONUTF8=1` |

更多排错见 `references/排错.md`。

## 资源

- `scripts/gjocr_run.py` —— 入口，处理 sys.path 与依赖自检
- `scripts/gjocr_fmt.py` —— 排版读本（OCR 之后：四柱行、大运起段、版心页脚单列、字符对齐闸）
- `scripts/gjocr_segments.py` —— 标点层首尾两步（排版读本 → segments.jsonl；标点层 jsonl → 标点读本，校验页号与原文）
- `scripts/gjocr_punc.py` —— 断句标点层（模型后端 / 带标点文本转位点表；字符对齐闸 + 体检）
- `scripts/gjocr_refine.py` —— 标点层二轮打磨（套语规则补标、错位修正、修标表、版心标题碎片清理）
- `scripts/gjocr_gapfill.py` —— 标点层三轮长缺口补标（dump 缺口任务 / merge 补标表并重算体检）
- `scripts/gjocr_*.py` —— 包本体模块（与入口同目录，无子目录）
  - `gjocr_layout.py` 切列与切字（投影、字格周期 DP、夹注判定）
  - `gjocr_imageops.py` 读图、二值化、去阴影、透视矫正、页级微倾斜检测
  - `gjocr_engine.py` 识别层（字拼行、双尺度比对、夹注切分判据）
  - `gjocr_pipeline.py` 单页组装（阅读序、置信度、页级质量门）
  - `gjocr_cli.py` 命令行主流程
  - `gjocr_termcheck.py` 术语密度与干支校验
  - `gjocr_names.py` 逐书专名表
  - `gjocr_paths.py` 书库/专名表/缓存目录配置
  - `terms.json` / `variants.json` / `protect.json` —— 456 条术语集与异形表（也在 `scripts/` 下）
- `references/原理与实测.md` —— 为什么这么设计、实测数据、走过的弯路、与开源同类项目的对比
- `references/专名表判据.md` —— 覆盖率判据、四道闸、安全替换规则
- `references/排错.md` —— 分层排查
- `references/断句标点口径.md` —— 断句标点层定稿口径（三层流程、位点表与 TSV 格式、阈值、评测口径、坑清单、定稿残余）
- `references/示例-专名表.json` —— 格式样例（代号书名、占位内容），含 `not_fixed` 负样本台账
- `requirements-punc.txt` —— 标点层可选依赖（opencc / torch / transformers），装在独立 venv
- `scripts/grow.py` —— 成长档案薄壳（见下节）

## 成长档案

本包已接入 `mingli-growth` 统一引擎。入口 `scripts/grow.py`，命名空间 `guji-ocr`（显示名「古籍OCR校勘」，前缀 `GO`，模板 `free`），档案在其 `grow/cases.jsonl`（首次记录自动建）。

记什么：每一次人工校勘的反馈，不是预判。适合记三类——① 错字纠正（OCR 认错、专名表漏收）；② 标点纠正（规则误补、修标表态）；③ 版式坑（某书某页翻车与处置）。事后积累成候选专名表与规则判据，比凭印象改规则可靠。

```bash
"$PY" <技能目录>/scripts/grow.py record --domain 示例书 --kind 错字 --wrong 琭 --right 璟 --page 12 --note "专名表候选"
"$PY" <技能目录>/scripts/grow.py record --domain 示例书 --kind 标点 --seg S2052 --note "运，中 错位，乱码夹干支，保留"
"$PY" <技能目录>/scripts/grow.py list
"$PY" <技能目录>/scripts/grow.py stats --by domain
"$PY" <技能目录>/scripts/grow.py feedback --id <记录id> --verdict 已采纳 --note "已写进专名表"
```

纪律同其他包：一行一条、只追加，原行不改写；回填用 `feedback`。成长反馈不自动改任何脚本或表，改表仍走第 3 步的 `--dry` / `--apply`。
