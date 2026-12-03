# -*- coding: utf-8 -*-
"""mingli-growth · 命名空间登记表

每一行 = 一个技能包的成长档案「身份」。全机唯一真源：
包内 `scripts/grow.py` 只是薄壳，第二行调用 `shell.main("<ns>")`。

登记字段
--------
pkg        包标识，写进每行的 `pkg`（跨包汇总靠它）
label      中文显示名
store      档案位置。相对路径以 skills 根为基准，也可写绝对路径
           目录 → 读 <目录>/cases.jsonl；也可直接给 .jsonl
profile    默认档案模板（见 engine.PROFILES）
pkg_from   行内哪个字段优先作 pkg（如 meihua 六件套共用库、用 skill 字段区分）
group      聚合组：同组各包的库合并统计（meihua 六个互相看得见）
id_prefix  自动编号前缀
verdict_map 本包判定词 → 引擎词（如「符」→hit、「一致」→hit）
ext        业务钩子模块（相对包目录），提供 build/stats_extra/subcommands
note       为什么这么登记
"""

import os

ROOT = os.path.expanduser("~/.workbuddy/skills")
DATA_HOME = os.path.expanduser("~/.workbuddy/skill-data")

# ---------------------------------------------------------------- 通词表
# 只放「跨包通用、含义无争议」的别名；有争议的一律进各包 verdict_map。
COMMON_VERDICT = {
    "应验": "hit", "准": "hit", "中": "hit",
    "部分应验": "partial", "半验": "partial", "部分准": "partial",
    "不应验": "miss", "不准": "miss", "不中": "miss", "失误": "miss",
    "未验": "pending", "未到": "pending", "待验": "pending",
    "存疑": "void", "作废": "void", "不计": "void", "无效": "void",
}

_MEIHUA = dict(store="{ns}/grow", profile="meihua-case", group="meihua",
               pkg_from="skill", id_prefix="MH")

NAMESPACES = {
    # ---------------- 梅花易数六件套（共用一个聚合组）
    "meihua-yishu": dict(_MEIHUA, label="梅花·总纲",
                         note="六件套共用 grow 库；统计按 skill 字段分开"),
    "meihua-qigua": dict(_MEIHUA, label="梅花·起卦"),
    "meihua-tiyong": dict(_MEIHUA, label="梅花·体用"),
    "meihua-yingqi": dict(_MEIHUA, label="梅花·应期"),
    "meihua-waiying": dict(_MEIHUA, label="梅花·外应"),
    "meihua-fenshi": dict(_MEIHUA, label="梅花·分事"),

    # ---------------- 子平八格（同源实现，一份字段）
    "ziping-cai-ge": dict(store="ziping-cai-ge/grow", profile="bazi-case",
                          id_prefix="ZQ", label="子平·财格"),
    "ziping-lu-ren-ge": dict(store="ziping-lu-ren-ge/grow", profile="bazi-case",
                             id_prefix="ZL", label="子平·禄刃格"),
    "ziping-sha-ge": dict(store="ziping-sha-ge/grow", profile="bazi-case",
                          id_prefix="ZS", label="子平·杀格"),
    "ziping-shangguan-ge": dict(store="ziping-shangguan-ge/grow", profile="bazi-case",
                                id_prefix="ZG", label="子平·伤官格"),
    "ziping-xingyun": dict(store="ziping-xingyun/grow", profile="bazi-case",
                           id_prefix="ZX", label="子平·行运"),
    "ziping-yin-ge": dict(store="ziping-yin-ge/grow", profile="bazi-case",
                          id_prefix="ZY", label="子平·印格"),
    "ziping-za-ge": dict(store="ziping-za-ge/grow", profile="bazi-case",
                         id_prefix="ZZ", label="子平·杂格"),
    "ziping-zhengguan-ge": dict(store="ziping-zhengguan-ge/grow", profile="bazi-case",
                                id_prefix="ZA", label="子平·正官格"),

    # ---------------- 命理三大家
    "liangxiangrun-bazi": dict(
        store="liangxiangrun-bazi/grow", profile="bazi-case", id_prefix="LX",
        label="梁湘润批八字",
        verdict_map={"符": "hit", "偏": "miss", "说不清": "void"},
        ext="scripts/grow_ext.py",
        note="判定词是「符/偏/说不清」，不是应验/不应验；分节命中率属业务统计"),
    "panshu-mangpai": dict(store="panshu-mangpai/grow", profile="bazi-case",
                           id_prefix="MP", label="盲派判书",
                           note="MANGPAI_GROW_DIR 环境变量仍可覆盖"),
    "panshu-sanmingtonghui": dict(store="panshu-sanmingtonghui/grow",
                                  profile="sanming-case", id_prefix="SM",
                                  label="三命通会",
                                  ext="scripts/grow_ext.py",
                                  note="中文键盘面＋分层打分，校验走 sanming-case"),
    "ziping-liang-bazi": dict(store="ziping-liang-bazi/engine/成长/案例库.jsonl", profile="free",
                              id_prefix="H", label="子平梁（engine）",
                              ext="engine/zplcore/grow_ext.py",
                              note="自有 kind=case/feedback 结构，已是只增不改"),
    "ziyou-qiankun": dict(store="ziyou-qiankun/grow", profile="free",
                          id_prefix="QK", label="字由乾坤",
                          ext="scripts/grow_ext.py",
                          note="按字取象，record 需从 char/item 派生"),

    # ---------------- 拟经数书
    "taixuan-jing": dict(store="taixuan-jing/grow", profile="free",
                         id_prefix="TX", label="太玄经",
                         note="首赞排历与玄数；案例记「日期→首赞」与事后核验"),
    "nijing-sanshu": dict(store="nijing-sanshu/grow", profile="free",
                          id_prefix="NJ", label="拟经三书",
                          note="元包·潜虚·洪範皇極；案例记七项解剖的填表与横向比对"),

    # ---------------- 占法
    "liuyao-wengua": dict(store="liuyao-wengua/grow", profile="free",
                          id_prefix="LY", label="六爻问卦",
                          ext="scripts/grow_ext.py",
                          note="卦名/装卦需归一，record 有业务规范化"),
    "qimen-dunjia": dict(store="qimen-dunjia/成长/案例库.jsonl", profile="free",
                         id_prefix="Q", label="奇门遁甲",
                         ext="scripts/grow_ext.py",
                         note="record 需复算值符值使并写 items"),
    "ziwei-doushu": dict(store="ziwei-doushu/成长/案例库.jsonl", profile="free",
                         id_prefix="ZW", label="紫微斗数",
                         ext="scripts/grow_ext.py",
                         exclude_items=("四派交叉验证",),
                         note="已有 222 条只增不改的库；「四派交叉验证」原脚本未计入科目，沿用"),
    "xuankong-feixing-kaipan": dict(store=os.path.join(DATA_HOME, "xuankong-feixing-kaipan",
                                                      "案例库.jsonl"),
                                    profile="free", id_prefix="X", label="玄空飞星",
                                    ext="scripts/grow_ext.py",
                                    note="数据在 skill-data，故意不随技能升级覆盖"),

    # ---------------- 字与文
    "hanzi-wuxing": dict(store=os.path.join(DATA_HOME, "hanzi-wuxing", "案例库.jsonl"),
                         profile="free",
                         id_prefix="HW", label="汉字五行",
                         note="record 只吃 JSON（单条或批量），无需业务钩子；"
                              "数据在 skill-data，故意不随技能升级覆盖（2026-12-03 迁）"),
    "wuxing-dayi": dict(store="wuxing-dayi/grow", profile="entry-case",
                        id_prefix="WD", label="五行大义", raw_verdict=True,
                        note="条文核查（一致/冲突/修正/存疑），不是预测命中，"
                             "故 raw_verdict=True：只出分布，不算应验率"),
    "mingxue-sanjia": dict(store="mingxue-sanjia/成长/案例库.jsonl", profile="free",
                          id_prefix="SJ", label="命学三家",
                          ext="scripts/grow_ext.py",
                          note="一条命例挂多条 findings，feedback 按 item 分条"),
    # ---------------- 新接入（onboard luoluzi-liuqin-gugua）
    "luoluzi-liuqin-gugua": dict(store="luoluzi-liuqin-gugua/grow", profile="bazi-case",
                                   id_prefix="LL", label="禄珞子·六亲孤寡"),
    # ---------------- 新接入（onboard luoluzi-luma-caigui）
    "luoluzi-luma-caigui": dict(store="luoluzi-luma-caigui/grow", profile="bazi-case",
                                  id_prefix="LL2", label="禄珞子·禄马财贵"),
    # ---------------- 新接入（onboard luoluzi-sanming-sanyuan）
    "luoluzi-sanming-sanyuan": dict(store="luoluzi-sanming-sanyuan/grow", profile="bazi-case",
                                      id_prefix="LS", label="禄珞子·三命·三元"),
    # ---------------- 新接入（onboard luoluzi-shensha-jiugong）
    "luoluzi-shensha-jiugong": dict(store="luoluzi-shensha-jiugong/grow", profile="bazi-case",
                                      id_prefix="LJ", label="禄珞子·神煞·九宫"),
    # ---------------- 新接入（onboard luoluzi-yunxian-qifa）
    "luoluzi-yunxian-qifa": dict(store="luoluzi-yunxian-qifa/grow", profile="bazi-case",
                                   id_prefix="LY2", label="禄珞子·运限起法"),
    # ---------------- 新接入（onboard wuxing-jingji-lumingfa）
    # ---------------- 新接入（2026-11-19 补成长功能）
    "tieban-shenshu": dict(store="tieban-shenshu/grow", profile="bazi-case",
                           id_prefix="TB", label="铁板神数",
                           ext="scripts/grow_ext.py",
                           note="一条命书挂八类条文（性情/父母/兄弟/婚姻/子女/事业/财帛/康宁），"
                                "按盘统计会把八条压成一条，故走 ext 的 stats_extra 分节；"
                                "plate_calc 由 yansuan 复算存档，防「当时算的」变成口头话"),
    "wuxing-jingji-lumingfa": dict(store="wuxing-jingji-lumingfa/grow", profile="bazi-case",
                                     id_prefix="WJ", label="五行精纪·禄命法",
                                     ext="scripts/grow_ext.py",
                                     note="八科（层次/体用/格局/用神/六亲/寿夭/性情/大运），"
                                          "一条 finding 一单元；旧外部引擎库已冻结"),
    # ---------------- 新接入（onboard ps-bazi-chengxiang）
    # ---------------- 新接入（2026-11-24 onboard wsa9boss，源自 AtomGit jyjy2025/WSA9BOSS）
    "wsa9boss": dict(store="wsa9boss/grow", profile="bazi-case",
                     id_prefix="A9", label="谁是A9大佬·财运断法",
                     note="野生你盘叔断财富层级（A9亿级/A8千万级/打工层）＋发运/破财，"
                          "每条判读（级别、发运、破财）均可回填应验"),
    "ps-bazi-chengxiang": dict(store="ps-bazi-chengxiang/grow", profile="bazi-case",
                                 id_prefix="PC", label="八字成象", raw_verdict=True,
                                 note="本包不出断语，产出是画＋诗＋白话。反馈记的是「象贴不贴、"
                                      "共鸣还是偏移」，属主观核对而非应验，故 raw_verdict=True："
                                      "只出分布，不折算命中率。"),
    # ---------------- 新接入（onboard weili-zonggang）
    "weili-zonggang": dict(store="weili-zonggang/grow", profile="bazi-case",
                             id_prefix="WZ", label="韦千里·总纲"),  # 2026-11-27 补：其余 8 包同日接齐
    # ---------------- 新接入（onboard bazi-mbti）
    "bazi-mbti": dict(store="bazi-mbti/grow", profile="free",
                        id_prefix="BM", label="bazi-mbti"),
    # ---------------- 新接入（onboard ditiansui-jd-guansha-shangguan）
    "ditiansui-jd-guansha-shangguan": dict(store="ditiansui-jd-guansha-shangguan/grow", profile="bazi-case",
                                             id_prefix="DS", label="滴天髓·guansha·伤官"),
    # ---------------- 新接入（onboard ditiansui-jd-hannuan-zaoshi）
    "ditiansui-jd-hannuan-zaoshi": dict(store="ditiansui-jd-hannuan-zaoshi/grow", profile="bazi-case",
                                          id_prefix="DZ", label="滴天髓·hannuan·zaoshi"),
    # ---------------- 新接入（onboard ditiansui-jd-hezhi）
    "ditiansui-jd-hezhi": dict(store="ditiansui-jd-hezhi/grow", profile="bazi-case",
                                 id_prefix="DH", label="滴天髓·hezhi"),
    # ---------------- 新接入（onboard ditiansui-jd-liuqin-nvming）
    "ditiansui-jd-liuqin-nvming": dict(store="ditiansui-jd-liuqin-nvming/grow", profile="bazi-case",
                                         id_prefix="DN", label="滴天髓·六亲·女命"),
    # ---------------- 新接入（onboard ditiansui-jd-qingzhuo）
    "ditiansui-jd-qingzhuo": dict(store="ditiansui-jd-qingzhuo/grow", profile="bazi-case",
                                    id_prefix="DQ", label="滴天髓·清浊"),
    # ---------------- 新接入（onboard ditiansui-jd-shuaiwang）
    "ditiansui-jd-shuaiwang": dict(store="ditiansui-jd-shuaiwang/grow", profile="bazi-case",
                                     id_prefix="DS2", label="滴天髓·衰旺"),
    # ---------------- 新接入（onboard ditiansui-jd-suiyun）
    "ditiansui-jd-suiyun": dict(store="ditiansui-jd-suiyun/grow", profile="bazi-case",
                                  id_prefix="DS3", label="滴天髓·岁运"),
    # ---------------- 新接入（onboard ditiansui-jd-tiyong）
    "ditiansui-jd-tiyong": dict(store="ditiansui-jd-tiyong/grow", profile="bazi-case",
                                  id_prefix="DT2", label="滴天髓·体用"),
    # ---------------- 新接入（onboard ditiansui-jd-xingxiang）
    "ditiansui-jd-xingxiang": dict(store="ditiansui-jd-xingxiang/grow", profile="bazi-case",
                                     id_prefix="DX", label="滴天髓·xingxiang"),
    # ---------------- 新接入（onboard ditiansui-jd-yuanliu-tongguan）
    "ditiansui-jd-yuanliu-tongguan": dict(store="ditiansui-jd-yuanliu-tongguan/grow", profile="bazi-case",
                                            id_prefix="DY", label="滴天髓·源流通贯"),
    # ---------------- 新接入（onboard jilu-caifu）
    "jilu-caifu": dict(store="jilu-caifu/grow", profile="free",
                         id_prefix="JC", label="jilu-caifu"),
    # ---------------- 新接入（onboard jilu-hunyin）
    "jilu-hunyin": dict(store="jilu-hunyin/grow", profile="free",
                          id_prefix="JH", label="jilu-hunyin"),
    # ---------------- 新接入（onboard jilu-shiye）
    "jilu-shiye": dict(store="jilu-shiye/grow", profile="free",
                         id_prefix="JS", label="jilu-shiye"),
    # ---------------- 新接入（onboard liangxi-mingxue）
    "liangxi-mingxue": dict(store="liangxi-mingxue/grow", profile="bazi-case",
                              id_prefix="LM", label="梁氏命学·mingxue"),
    # ---------------- 新接入（onboard mingli-renge-dingwei）
    "mingli-renge-dingwei": dict(store="mingli-renge-dingwei/grow", profile="free",
                                   id_prefix="MD", label="mingli-renge-dingwei"),
    # ---------------- 新接入（onboard mingli-yuanzhuo）
    "mingli-yuanzhuo": dict(store="mingli-yuanzhuo/grow", profile="free",
                              id_prefix="MY", label="mingli-yuanzhuo"),
    # ---------------- 新接入（onboard mingyun-xuanya）
    "mingyun-xuanya": dict(store="mingyun-xuanya/grow", profile="free",
                             id_prefix="MX", label="mingyun-xuanya"),
    # ---------------- 新接入（onboard rtq-chuancheng-pingjia）
    "rtq-chuancheng-pingjia": dict(store="rtq-chuancheng-pingjia/grow", profile="bazi-case",
                                     id_prefix="RP", label="滴天髓阐微·chuancheng-pingjia"),
    # ---------------- 新接入（onboard rtq-panshu）
    "rtq-panshu": dict(store="rtq-panshu/grow", profile="bazi-case",
                         id_prefix="RT", label="滴天髓阐微·panshu"),
    # ---------------- 新接入（onboard rtq-ren-tieqiao）
    "rtq-ren-tieqiao": dict(store="rtq-ren-tieqiao/grow", profile="bazi-case",
                              id_prefix="RT2", label="滴天髓阐微·ren-tieqiao"),
    # ---------------- 新接入（onboard rtq-thought-provenance）
    "rtq-thought-provenance": dict(store="rtq-thought-provenance/grow", profile="bazi-case",
                                     id_prefix="RP2", label="滴天髓阐微·thought-provenance"),
    # ---------------- 新接入（onboard rtq-version-collation）
    "rtq-version-collation": dict(store="rtq-version-collation/grow", profile="bazi-case",
                                    id_prefix="RC", label="滴天髓阐微·version-collation"),
    # ---------------- 新接入（onboard rtq-xlw-buzhu）
    "rtq-xlw-buzhu": dict(store="rtq-xlw-buzhu/grow", profile="bazi-case",
                            id_prefix="RB", label="滴天髓阐微·xlw-buzhu"),
    # ---------------- 新接入（onboard sanming-cai-ge）
    "sanming-cai-ge": dict(store="sanming-cai-ge/grow", profile="bazi-case",
                             id_prefix="SC", label="三命·财格"),
    # ---------------- 新接入（onboard sanming-naying）
    "sanming-naying": dict(store="sanming-naying/grow", profile="bazi-case",
                             id_prefix="SN", label="三命·naying"),
    # ---------------- 新接入（onboard sanming-nvming）
    "sanming-nvming": dict(store="sanming-nvming/grow", profile="bazi-case",
                             id_prefix="SY", label="三命·女命"),
    # ---------------- 新接入（onboard sanming-qisha-ge）
    "sanming-qisha-ge": dict(store="sanming-qisha-ge/grow", profile="bazi-case",
                               id_prefix="SG", label="三命·七杀格"),
    # ---------------- 新接入（onboard sanming-rishi）
    "sanming-rishi": dict(store="sanming-rishi/grow", profile="bazi-case",
                            id_prefix="SR", label="三命·rishi"),
    # ---------------- 新接入（onboard sanming-shensha）
    "sanming-shensha": dict(store="sanming-shensha/grow", profile="bazi-case",
                              id_prefix="SS", label="三命·神煞"),
    # ---------------- 新接入（onboard sanming-tongyong）
    "sanming-tongyong": dict(store="sanming-tongyong/grow", profile="bazi-case",
                               id_prefix="ST", label="三命·tongyong"),
    # ---------------- 新接入（onboard sanming-waige）
    "sanming-waige": dict(store="sanming-waige/grow", profile="bazi-case",
                            id_prefix="SW", label="三命·外格"),
    # ---------------- 新接入（onboard sanming-yinshi-ge）
    "sanming-yinshi-ge": dict(store="sanming-yinshi-ge/grow", profile="bazi-case",
                                id_prefix="SG2", label="三命·yinshi·格"),
    # ---------------- 新接入（onboard sanming-zhengguan-ge）
    "sanming-zhengguan-ge": dict(store="sanming-zhengguan-ge/grow", profile="bazi-case",
                                   id_prefix="SG3", label="三命·正官格"),
    # ---------------- 新接入（onboard shenfeng-sk01-bingyao）
    "shenfeng-sk01-bingyao": dict(store="shenfeng-sk01-bingyao/grow", profile="bazi-case",
                                    id_prefix="SB", label="神峰通考·bingyao"),
    # ---------------- 新接入（onboard shenfeng-sk02-zhengguan-ge）
    "shenfeng-sk02-zhengguan-ge": dict(store="shenfeng-sk02-zhengguan-ge/grow", profile="bazi-case",
                                         id_prefix="SF", label="神峰通考·正官格"),
    # ---------------- 新接入（onboard shenfeng-sk03-qisha-ge）
    "shenfeng-sk03-qisha-ge": dict(store="shenfeng-sk03-qisha-ge/grow", profile="bazi-case",
                                     id_prefix="SG4", label="神峰通考·七杀格"),
    # ---------------- 新接入（onboard shenfeng-sk04-cai-ge）
    "shenfeng-sk04-cai-ge": dict(store="shenfeng-sk04-cai-ge/grow", profile="bazi-case",
                                   id_prefix="SC2", label="神峰通考·财格"),
    # ---------------- 新接入（onboard shenfeng-sk05-yin-ge）
    "shenfeng-sk05-yin-ge": dict(store="shenfeng-sk05-yin-ge/grow", profile="bazi-case",
                                   id_prefix="SY2", label="神峰通考·印格"),
    # ---------------- 新接入（onboard shenfeng-sk06-shishang-ge）
    "shenfeng-sk06-shishang-ge": dict(store="shenfeng-sk06-shishang-ge/grow", profile="bazi-case",
                                        id_prefix="SG5", label="神峰通考·食伤·格"),
    # ---------------- 新接入（onboard shenfeng-sk07-renjie-ge）
    "shenfeng-sk07-renjie-ge": dict(store="shenfeng-sk07-renjie-ge/grow", profile="bazi-case",
                                      id_prefix="SG6", label="神峰通考·renjie·格"),
    # ---------------- 新接入（onboard shenfeng-sk08-waige）
    "shenfeng-sk08-waige": dict(store="shenfeng-sk08-waige/grow", profile="bazi-case",
                                  id_prefix="SW2", label="神峰通考·外格"),
    # ---------------- 新接入（onboard shenfeng-sk09-miu-shuo-bianxi）
    "shenfeng-sk09-miu-shuo-bianxi": dict(store="shenfeng-sk09-miu-shuo-bianxi/grow", profile="bazi-case",
                                            id_prefix="SB2", label="神峰通考·miu·shuo·bianxi"),
    # ---------------- 新接入（onboard shenfeng-sk10-duanshi-liuqin）
    "shenfeng-sk10-duanshi-liuqin": dict(store="shenfeng-sk10-duanshi-liuqin/grow", profile="bazi-case",
                                           id_prefix="SL", label="神峰通考·断时·六亲"),
    # ---------------- 新接入（onboard tianming-zhicheng）
    "tianming-zhicheng": dict(store="tianming-zhicheng/grow", profile="free",
                                id_prefix="TZ", label="tianming-zhicheng"),
    # ---------------- 新接入（onboard tongren-mingdian）
    "tongren-mingdian": dict(store="tongren-mingdian/grow", profile="free",
                               id_prefix="TM", label="tongren-mingdian"),
    # ---------------- 新接入（onboard weili-cai，2026-11-27 补成长薄壳）
    "weili-cai": dict(store="weili-cai/grow", profile="bazi-case",
                        id_prefix="WC", label="韦千里·财格"),
    # ---------------- 新接入（onboard weili-qisha）
    "weili-qisha": dict(store="weili-qisha/grow", profile="bazi-case",
                          id_prefix="WQ", label="韦千里·七杀格"),
    # ---------------- 新接入（onboard weili-shangguan）
    "weili-shangguan": dict(store="weili-shangguan/grow", profile="bazi-case",
                              id_prefix="WS", label="韦千里·伤官格"),
    # ---------------- 新接入（onboard weili-shishang）
    "weili-shishang": dict(store="weili-shishang/grow", profile="bazi-case",
                             id_prefix="WL", label="韦千里·食神格"),
    # ---------------- 新接入（onboard weili-tiyao）
    "weili-tiyao": dict(store="weili-tiyao/grow", profile="bazi-case",
                          id_prefix="WT", label="韦千里·八字提要"),
    # ---------------- 新接入（onboard weili-waige）
    "weili-waige": dict(store="weili-waige/grow", profile="bazi-case",
                          id_prefix="WW", label="韦千里·外格"),
    # ---------------- 新接入（onboard weili-yin）
    "weili-yin": dict(store="weili-yin/grow", profile="bazi-case",
                        id_prefix="WY", label="韦千里·印绶格"),
    # ---------------- 新接入（onboard weili-zhengguan）
    "weili-zhengguan": dict(store="weili-zhengguan/grow", profile="bazi-case",
                              id_prefix="WZ2", label="韦千里·正官格"),
    # ---------------- 新接入（onboard wuxing-dayun）
    "wuxing-dayun": dict(store="wuxing-dayun/grow", profile="bazi-case",
                           id_prefix="WX", label="五行·大运"),
    # ---------------- 新接入（onboard wuxing-ganshen）
    "wuxing-ganshen": dict(store="wuxing-ganshen/grow", profile="bazi-case",
                             id_prefix="WG", label="五行·干神"),
    # ---------------- 新接入（onboard wuxing-jiankang）
    "wuxing-jiankang": dict(store="wuxing-jiankang/grow", profile="bazi-case",
                              id_prefix="WJ2", label="五行·健康"),
    # ---------------- 新接入（onboard wuxing-jishen）
    "wuxing-jishen": dict(store="wuxing-jishen/grow", profile="bazi-case",
                            id_prefix="WJ3", label="五行·吉神"),
    # ---------------- 新接入（onboard wuxing-mingli）
    "wuxing-mingli": dict(store="wuxing-mingli/grow", profile="bazi-case",
                            id_prefix="WM", label="五行·命理"),
    # ---------------- 新接入（onboard wuxing-nayin）
    "wuxing-nayin": dict(store="wuxing-nayin/grow", profile="bazi-case",
                           id_prefix="WN", label="五行·纳音"),
    # ---------------- 新接入（onboard wuxing-sanyuan）
    "wuxing-sanyuan": dict(store="wuxing-sanyuan/grow", profile="bazi-case",
                             id_prefix="WS2", label="五行·三元"),
    # ---------------- 新接入（onboard wuxing-xiongshen）
    "wuxing-xiongshen": dict(store="wuxing-xiongshen/grow", profile="bazi-case",
                               id_prefix="WX2", label="五行·凶神"),
    # ---------------- 新接入（onboard yuanhai-cai-ge）
    "yuanhai-cai-ge": dict(store="yuanhai-cai-ge/grow", profile="bazi-case",
                             id_prefix="YC", label="渊海子平·财格"),
    # ---------------- 新接入（onboard yuanhai-dayun）
    "yuanhai-dayun": dict(store="yuanhai-dayun/grow", profile="bazi-case",
                            id_prefix="YD", label="渊海子平·大运"),
    # ---------------- 新接入（onboard yuanhai-jianlu-yueren-ge）
    "yuanhai-jianlu-yueren-ge": dict(store="yuanhai-jianlu-yueren-ge/grow", profile="bazi-case",
                                       id_prefix="YG", label="渊海子平·jianlu·yueren·格"),
    # ---------------- 新接入（onboard yuanhai-jibing）
    "yuanhai-jibing": dict(store="yuanhai-jibing/grow", profile="bazi-case",
                             id_prefix="YJ", label="渊海子平·疾病"),
    # ---------------- 新接入（onboard yuanhai-nayin）
    "yuanhai-nayin": dict(store="yuanhai-nayin/grow", profile="bazi-case",
                            id_prefix="YN", label="渊海子平·纳音"),
    # ---------------- 新接入（onboard yuanhai-nvming-shensha）
    "yuanhai-nvming-shensha": dict(store="yuanhai-nvming-shensha/grow", profile="bazi-case",
                                     id_prefix="YS", label="渊海子平·女命·神煞"),
    # ---------------- 新接入（onboard yuanhai-qisha-ge）
    "yuanhai-qisha-ge": dict(store="yuanhai-qisha-ge/grow", profile="bazi-case",
                               id_prefix="YH", label="渊海子平·七杀格"),
    # ---------------- 新接入（onboard yuanhai-shishang-ge）
    "yuanhai-shishang-ge": dict(store="yuanhai-shishang-ge/grow", profile="bazi-case",
                                  id_prefix="YG2", label="渊海子平·食伤·格"),
    # ---------------- 新接入（onboard yuanhai-waige）
    "yuanhai-waige": dict(store="yuanhai-waige/grow", profile="bazi-case",
                            id_prefix="YW", label="渊海子平·外格"),
    # ---------------- 新接入（onboard yuanhai-xingqing）
    "yuanhai-xingqing": dict(store="yuanhai-xingqing/grow", profile="bazi-case",
                               id_prefix="YX", label="渊海子平·性情"),
    # ---------------- 新接入（onboard yuanhai-yin-ge）
    "yuanhai-yin-ge": dict(store="yuanhai-yin-ge/grow", profile="bazi-case",
                             id_prefix="YY", label="渊海子平·印格"),
    # ---------------- 新接入（onboard yuanhai-zhengguan-ge）
    "yuanhai-zhengguan-ge": dict(store="yuanhai-zhengguan-ge/grow", profile="bazi-case",
                                   id_prefix="YG3", label="渊海子平·正官格"),
    # ---------------- 新接入（onboard yueyan-biange）
    "yueyan-biange": dict(store="yueyan-biange/grow", profile="bazi-case",
                            id_prefix="YB", label="月岩·变格"),
    # ---------------- 新接入（onboard yueyan-duanshi）
    "yueyan-duanshi": dict(store="yueyan-duanshi/grow", profile="bazi-case",
                             id_prefix="YD2", label="月岩·断时"),
    # ---------------- 新接入（onboard yueyan-kanning）
    "yueyan-kanning": dict(store="yueyan-kanning/grow", profile="bazi-case",
                             id_prefix="YK", label="月岩·看命"),
    # ---------------- 新接入（onboard yueyan-shishen）
    "yueyan-shishen": dict(store="yueyan-shishen/grow", profile="bazi-case",
                             id_prefix="YS2", label="月岩·shishen"),
    # ---------------- 新接入（onboard yueyan-xingqing-nvming）
    "yueyan-xingqing-nvming": dict(store="yueyan-xingqing-nvming/grow", profile="bazi-case",
                                     id_prefix="YN2", label="月岩·性情·女命"),
    # ---------------- 新接入（onboard ziping-liang-prob）
    "ziping-liang-prob": dict(store="ziping-liang-prob/grow", profile="bazi-case",
                                id_prefix="ZP", label="子平·liang·prob"),
    # ---------------- 新接入（onboard ziping-liang-quangui）
    "ziping-liang-quangui": dict(store="ziping-liang-quangui/grow", profile="bazi-case",
                                   id_prefix="ZQ2", label="子平·liang·全归"),
    # ---------------- 新接入（onboard ziping-liang-ronghe）
    "ziping-liang-ronghe": dict(store="ziping-liang-ronghe/grow", profile="bazi-case",
                                  id_prefix="ZR", label="子平·liang·ronghe"),
    # ---------------- 新接入（onboard ziping-nayin-tiyong）
    "ziping-nayin-tiyong": dict(store="ziping-nayin-tiyong/grow", profile="bazi-case",
                                  id_prefix="ZN", label="子平·纳音体用"),
    # ---------------- 新接入（onboard ziping-panshu）
    "ziping-panshu": dict(store="ziping-panshu/grow", profile="bazi-case",
                            id_prefix="ZP2", label="子平·panshu"),
    # ---------------- 新接入（onboard ziping-zhenquan-zong）
    "ziping-zhenquan-zong": dict(store="ziping-zhenquan-zong/grow", profile="bazi-case",
                                   id_prefix="ZZ2", label="子平·真诠宗"),
    # ---------------- 新接入（heluo-lishu，已有薄壳，仅登记）
    "heluo-lishu": dict(store=os.path.join(DATA_HOME, "heluo-lishu", "案例库.jsonl"),
                        profile="free",
                        id_prefix="HL", label="河洛理数",
                        note="薄壳原已存在，接入时只登记命名空间，不覆盖现有脚本；"
                             "数据在 skill-data，故意不随技能升级覆盖（2026-12-03 迁）"
                             "；旧库 data/growth.jsonl 未迁，只做口径对照"),
    # ---------------- 新接入（lu-zhiji-bazi，2026-11-30 建）
    "lu-zhiji-bazi": dict(store="lu-zhiji-bazi/grow", profile="bazi-case",
                          id_prefix="LZ", label="陆致极·四视角八字",
                          note="黑箱四视角体系；一条命例可挂四个视角结论，"
                               "四视角分别记 lie/ge/yong/xiang 字段，不合并成一句"),
    # ---------------- 新接入（onboard pshehun）
    "pshehun": dict(store="pshehun/grow", profile="bazi-case",
                      id_prefix="PH", label="盘叔合婚"),
    # ---------------- 新接入（mingli-quming，2026-12-01 建；原 psquming 改造版）
    "mingli-quming": dict(
        store="mingli-quming/grow", profile="naming-case", id_prefix="QM",
        label="四柱取名",
        verdict_map={"沿用": "hit", "满意": "hit", "不改": "hit", "无碍": "hit",
                     "将就": "partial", "小瑕": "partial",
                     "改名": "miss", "后悔": "miss", "被读错": "miss", "被起外号": "miss",
                     "未定": "pending", "待用": "pending"},
        ext="scripts/grow_ext.py",
        note="档案记的不是「预测准不准」，而是「这次取名凭什么这么取、后来名主怎么反馈」。"
             "盘面由 grow_ext.build() 现场复算（调包内 bazi.analyze），不手抄；"
             "判定词按名主／家长的实际处置收（沿用/将就/改名），不套应验两级"),
}

# 不登记：这些包的产出不是「预判」，没有可判读单元，接了只会得到空库。
# 理由写在这里，是为了让 onboard 自动拒绝，而不是靠人每次重新判断一遍。
SKIP = {
    "mingli-dangan": "档案机检器（status/audit/log），只读不改档",
    "mingli-growth": "引擎自身，无预判",
    "mingli-lifa": "历法底座，出的是干支不是断语",
    "mingxue-chuchu": "出处闸门机检器，判的是引文合法不合法",
    "mingxue-gujiku": "古籍库索引，条目不是预判",
    "mingxue-zhendian": "真典校勘，产出是校记",
    "mingxue-zonggang": "总纲指引，纯文档",
    "mingli-soushu": "书目索引",
    "panshu-soushu": "书目索引",
    "mingli-tuxiang": "图像处理工具",
}


def resolve(store):
    """store 声明 → 绝对路径。"""
    if os.path.isabs(store):
        return store
    return os.path.join(ROOT, store)


def get(ns):
    if ns not in NAMESPACES:
        raise KeyError("未登记的命名空间：%s（在 mingli-growth/growth/namespaces.py 加一行）" % ns)
    d = dict(NAMESPACES[ns])
    d.setdefault("pkg", ns)
    d.setdefault("group", ns)
    d.setdefault("pkg_from", None)
    d.setdefault("id_prefix", "REC")
    d.setdefault("verdict_map", {})
    d.setdefault("exclude_items", ())
    d.setdefault("raw_verdict", False)
    d.setdefault("ext", None)
    d.setdefault("label", ns)
    d["ns"] = ns
    d["store"] = str(d["store"]).replace("{ns}", ns)
    d["store_abs"] = resolve(d["store"])
    if d["ext"]:
        d["ext_abs"] = os.path.join(ROOT, ns, d["ext"]) if not os.path.isabs(d["ext"]) else d["ext"]
    return d


def stores_in_group(group):
    """同组各包的库路径（去重、保序）。"""
    out = []
    for ns, raw in NAMESPACES.items():
        if raw.get("group") == group:
            p = get(ns)["store_abs"]
            if p not in out:
                out.append(p)
    return out


def all_names():
    return sorted(NAMESPACES)
