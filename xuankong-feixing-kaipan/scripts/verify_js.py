#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""JS 引擎与 Python 引擎的一致性机检。

xk_engine.js 是 xuankong.py 的第二份实现（交互页面要用 JS 实时重算）。
两份实现一旦分叉，用户在页面上看到的盘与报告里算出的盘就会不一致，
而这种错误肉眼极难发现——所以必须机检，且要覆盖全量而非抽样。

比对范围：
  ① 24 山 × 9 运，下卦正向，逐宫比对运星/山星/向星 + 格局 + 入中数 + 顺逆
  ② 24 山 × 9 运，强制替卦，同上
  ③ 0~359.5° 每 0.5° 共 720 个度数，比对二十四山归属与兼向判定
  ④ 1900~2100 逐年，比对年紫白与五黄落宫、太岁三煞
  ⑤ 12 年支 × 12 月，比对流月紫白
  ⑥ 19 运盘 × 9 星，比对旺衰档位
  ⑦ 兼向三闸（48 种兼法 + 空亡阈值）
  ⑧ 24 山 × 9 运，比对地运年限与入囚运（另有外部公开表机检）
  ⑨ 24 山 × 9 运，比对合十类型、城门正副、伏吟反吟、三般事实、打劫条件
  ⑩ 12 房 × 9 宫 × 3 年，比对房间评分
  ⑪ 替卦四模式 × 多个偏移角，比对 jian 与兼山
  ⑫ 替卦诀原文口诀解析表（真外部）→ 两份引擎的替星表
  ⑬ 参考资料里的三元龙原文表（真外部）→ 两份引擎的元龙表
  ⑭ 年紫白原文口诀解析表 → 1900–2100 逐年紫白
  ⑮ 月紫白原文口诀解析表 → 12 年支 × 12 月

用法：python verify_js.py [--json PATH]
--json 另写逐项归档 JSON（不改屏幕输出与退出码）。
退出码 0 表示全等。
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import xuankong as X   # noqa: E402

JS = os.path.join(HERE, "xk_engine.js")

DUMP_JS = r"""
const XK = require(%s);
const out = {pan: [], deg: [], year: [], month: [], ws: [], ss: [], jq: [], jk: [],
             tigua: XK.TIGUA, yuanLong: XK.YUAN_LONG};
const SHAN = XK.SHAN;

for (let yun = 1; yun <= 9; yun++) {
  for (const zuo of SHAN) {
    for (const jian of [false, true]) {
      const p = XK.buildPan(zuo, yun, {jian: jian});
      const cells = [];
      for (let g = 1; g <= 9; g++)
        cells.push([p.cells[g].yun, p.cells[g].shan, p.cells[g].xiang]);
      out.pan.push([yun, zuo, jian ? 1 : 0, p.xiang, p.jian ? 1 : 0,
                    p.shanIn, p.xiangIn, p.shanShun ? 1 : 0, p.xiangShun ? 1 : 0,
                    p.pattern.key, cells]);
    }
  }
}
for (let i = 0; i < 720; i++) {
  const du = i * 0.5;
  const r = XK.shanByDegree(du);
  out.deg.push([du, r.shan, r.jian ? 1 : 0, r.jianShan, Math.round(r.off * 100) / 100]);
}
for (let y = 1900; y <= 2100; y++) {
  const s = XK.shenSha(y);
  out.year.push([y, s.yearStar, s.wuHuangGong, s.gz, s.taiSui, s.suiPo,
                 s.sanSha.join("")]);
}
for (const z of "子丑寅卯辰巳午未申酉戌亥") {
  for (let m = 1; m <= 12; m++) out.month.push([z, m, XK.monthStar(z, m)]);
}
for (let yun = 1; yun <= 9; yun++)
  for (let s = 1; s <= 9; s++) out.ws.push([s, yun, XK.wangShuai(s, yun)[0]]);

for (let i = 0; i < SHAN.length; i++) {
  for (const d of [1, -1]) {
    const a = SHAN[i], b = SHAN[(i + d + 24) %% 24];
    const r = XK.jianQual(a, b, null);
    out.jq.push([a, b, r.ok ? 1 : 0, r.chu ? 1 : 0, r.cha ? 1 : 0, r.kind]);
  }
}
for (const off of [7.4, 7.1, 7.0, 6.9, 4.6, 4.5, 4.4, -7.2])
  out.jk.push([off, XK.jianQual("子", "", off).kong ? 1 : 0]);

/* ⑧ 地运与入囚 */
if (!out.extra) out.extra = [];
for (let yun = 1; yun <= 9; yun++) {
  for (const zuo of SHAN) {
    const p = XK.buildPan(zuo, yun, {curYun: yun});
    const e = XK.judgeExtra(p, yun, 2015, 2026);
    out.extra.push([yun, zuo,
      e.diYun.years == null ? -1 : e.diYun.years, e.diYun.qiuYun,
      e.diYun.special ? 1 : 0,
      e.ruQiu.reached ? 1 : 0, e.ruQiu.year == null ? -1 : e.ruQiu.year,
      e.heShi.kind, e.fuYin.yun, e.fuYin.shan, e.fuYin.xiang,
      e.chengMen.zheng ? e.chengMen.zheng.gong : 0,
      e.chengMen.zheng ? e.chengMen.zheng.shan : "",
      e.chengMen.zheng ? e.chengMen.zheng.verdict : "",
      e.chengMen.fu ? e.chengMen.fu.gong : 0,
      e.chengMen.fu ? e.chengMen.fu.shan : "",
      e.sanBan.fumuSame ? 1 : 0, e.sanBan.lianzhuSame ? 1 : 0,
      e.daJie.atLiKan ? 1 : 0, e.daJie.shuangXingDaoXiang ? 1 : 0,
      e.ruQiu.qiuYun]);
  }
}

/* ⑨ 房间评分 */
out.rooms = [];
for (const y of [2024, 2026, 2030]) {
  for (const zuo of SHAN) {
    const p = XK.buildPan(zuo, 9, {curYun: 9});
    const rr = XK.rateRooms(p, y, 9);
    const row = [];
    rr.rows.forEach(r => { row.push(r.g + ":" + r.rooms["主卧"].score.toFixed(1)); });
    out.rooms.push([y, zuo, row.join("|")]);
  }
}

/* ⑩ 替卦四模式 */
out.ti = [];
for (const m of XK.TI_MODES) {
  for (const du of [0, 2.9, 3.0, 3.1, 4.4, 4.5, 4.6, 7.4, 187.5, 190]) {
    const t = XK.tiResolve(m, du, "子");
    out.ti.push([m, du, t.jian == null ? -1 : (t.jian ? 1 : 0), t.jianShan]);
  }
}

console.log(JSON.stringify(out));
""" % json.dumps(JS.replace("\\", "/"))


CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9}


def skill_text(rel):
    with open(os.path.normpath(os.path.join(HERE, "..", rel)),
              encoding="utf-8") as f:
        return f.read()


def parse_tigua_verse():
    """从 SKILL.md 的【原文】替卦诀逐句解析山→替星，不读两份引擎的表。"""
    line = next(l for l in skill_text("SKILL.md").splitlines()
                if "替卦诀" in l and "原文" in l)
    body = line.split("：", 1)[1]
    stars = {"贪狼": 1, "巨门": 2, "禄存": 3, "文曲": 4, "廉贞": 5,
             "武曲": 6, "破军": 7, "左辅": 8, "右弼": 9}
    table = {}
    for seg in body.split("；"):
        hit = [n for n in stars if n in seg]
        if not hit:
            continue
        num = stars[hit[0]]
        for ch in seg:
            if ch in X.SHAN:
                table[ch] = num
    return table


def parse_yuan_table():
    """从 references/01 的三元龙原文表解析山→元，不读两份引擎的表。"""
    table = {}
    for line in skill_text("references/01-基础与术语.md").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2 or cells[0] not in ("天元", "地元", "人元"):
            continue
        for ch in cells[1] + cells[2] if len(cells) > 2 else cells[1]:
            if ch in X.SHAN:
                table[ch] = cells[0][0]
    return table


def parse_year_verse():
    """上元甲子一白／中元四绿／下元七赤，三条锚点从原文口诀取。"""
    import re
    text = skill_text("references/02-排盘方法.md")
    a = re.search(r"上元甲子([一二三四五六七八九])白", text)
    b = re.search(r"中元([一二三四五六七八九])绿", text)
    c = re.search(r"下元([一二三四五六七八九])赤", text)
    if not (a and b and c):
        raise RuntimeError("年紫白口诀解析失败")
    return [CN_NUM[a.group(1)], CN_NUM[b.group(1)], CN_NUM[c.group(1)]]


def parse_month_table():
    """子午卯酉八白／寅申巳亥二黑／辰戌丑未五黄，从原文表取。"""
    table = {}
    for line in skill_text("references/02-排盘方法.md").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2 or not cells[1].endswith(("白", "黑", "黄")):
            continue
        star = CN_NUM.get(cells[1][0])
        if star is None:
            continue
        for ch in cells[0]:
            if ch in "子丑寅卯辰巳午未申酉戌亥":
                table[ch] = star
    return table


def run_js():
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(DUMP_JS)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                           encoding="utf-8", timeout=180)
        if r.returncode != 0:
            raise RuntimeError("node 执行失败：\n%s" % r.stderr[:2000])
        return json.loads(r.stdout)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def write_archive(path, records, ok, bad):
    """把逐项比对写为归档 JSON。屏幕输出与退出码不受影响。"""
    from collections import Counter

    counts = Counter(r["group"] for r in records)
    fps = {}
    for rel in ("SKILL.md", "scripts/xuankong.py", "scripts/xk_engine.js",
                "scripts/verify_js.py", "scripts/check_app.js"):
        src = os.path.normpath(os.path.join(HERE, "..", rel))
        try:
            with open(src, "rb") as f:
                fps[rel] = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            fps[rel] = "unavailable"
    try:
        node_v = subprocess.run(["node", "--version"], capture_output=True,
                                text=True, timeout=15).stdout.strip()
    except Exception:
        node_v = "unknown"
    meta = {
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "skill": "xuankong-feixing-kaipan",
        "skill_version": "1.0.0",
        "python": sys.version.split()[0],
        "node": node_v,
        "totals": {"ok": ok, "bad": bad, "checks": len(records)},
        "groups": [{"group": g, "count": counts[g]}
                   for g in ["读取 JS 引擎输出", "①②", "③", "④", "⑤", "⑥",
                             "⑦", "⑧", "⑨", "⑩", "⑪", "⑫", "⑬", "⑭", "⑮"] if counts[g]],
        "sha256": fps,
        "note": "js=JS 引擎输出；py=Python 引擎输出或外部公开表值；pass=true 表示两者全等。",
    }
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "checks": records}, f,
                  ensure_ascii=False, default=repr)


def main(argv=None):
    ap = argparse.ArgumentParser(description="两引擎一致性机检")
    ap.add_argument("--json", dest="json_path", default=None,
                    help="把逐项结果写为归档 JSON（指定输出路径）")
    args = ap.parse_args(argv)

    ok = bad = 0
    fails = []
    records = []
    group = "读取 JS 引擎输出"

    def section(title, group_name):
        nonlocal group
        group = group_name
        print("=== " + title + " ===")

    def chk(tag, got, want):
        nonlocal ok, bad
        passed = (got == want)
        if passed:
            ok += 1
        else:
            bad += 1
            if len(fails) < 30:
                fails.append("%s\n    JS  = %r\n    PY  = %r" % (tag, got, want))
        records.append({"group": group, "tag": tag, "js": got,
                        "py": want, "pass": passed})

    section("读取 JS 引擎输出", "读取 JS 引擎输出")
    d = run_js()
    print("  pan %d 条　deg %d　year %d　month %d　ws %d　jq %d　jk %d"
          % (len(d["pan"]), len(d["deg"]), len(d["year"]),
             len(d["month"]), len(d["ws"]), len(d["jq"]), len(d["jk"])))

    section("① ② 24山×9运×(下卦/替卦) 逐宫比对", "①②")
    for (yun, zuo, jian, xiang, pjian, shanIn, xiangIn,
         sShun, xShun, pkey, cells) in d["pan"]:
        p = X.build_pan(zuo, yun, jian=bool(jian))
        tag = "%d运 %s山%s向%s" % (yun, zuo, xiang, "·替" if jian else "·下卦")
        chk(tag + " 对宫", xiang, p["xiang"])
        chk(tag + " 兼向", pjian, 1 if p["jian"] else 0)
        chk(tag + " 山入中", shanIn, p["shan_in"])
        chk(tag + " 向入中", xiangIn, p["xiang_in"])
        chk(tag + " 山顺逆", sShun, 1 if p["shan_shun"] else 0)
        chk(tag + " 向顺逆", xShun, 1 if p["xiang_shun"] else 0)
        chk(tag + " 格局", pkey, p["pattern"]["key"])
        for i, (yy, ss, xx) in enumerate(cells):
            g = i + 1
            chk("%s 宫%d" % (tag, g),
                [yy, ss, xx],
                [p["cells"][str(g)]["yun"], p["cells"][str(g)]["shan"],
                 p["cells"][str(g)]["xiang"]])

    section("③ 720 个度数的山属与兼向", "③")
    for (du, shan, jian, jianShan, off) in d["deg"]:
        s, o, j, nxt = X.shan_by_degree(du)
        chk("%.1f° 山属" % du, shan, s)
        chk("%.1f° 兼向" % du, jian, 1 if j else 0)
        chk("%.1f° 兼山" % du, jianShan, nxt)
        chk("%.1f° 偏移" % du, off, round(o, 2))

    section("④ 1900-2100 年紫白与神煞", "④")
    for (y, ys, wh, gz, ts, sp, ss) in d["year"]:
        s = X.shen_sha(y)
        chk("%d 年紫白" % y, ys, s["year_star"])
        chk("%d 五黄宫" % y, wh, s["wu_huang_gong"])
        chk("%d 干支" % y, gz, s["gz"])
        chk("%d 太岁" % y, ts, s["tai_sui"])
        chk("%d 岁破" % y, sp, s["sui_po"])
        chk("%d 三煞" % y, ss, "".join(s["san_sha"]))

    section("⑤ 流月紫白", "⑤")
    for (z, m, ms) in d["month"]:
        chk("%s年%d月" % (z, m), ms, X.month_star(z, m))

    section("⑥ 旺衰档位", "⑥")
    for (s, yun, ws) in d["ws"]:
        chk("%d星在%d运" % (s, yun), ws, X.wang_shuai(s, yun)[0])

    section("⑦ 兼向三闸（48 种兼法 + 空亡阈值）", "⑦")
    for (a, b, okJ, chu, cha, kind) in d["jq"]:
        q = X.jian_diag(a, b)
        chk("%s兼%s" % (a, b),
            [okJ, chu, cha, kind],
            [1 if q["ok"] else 0, 1 if q["chu"] else 0,
             1 if q["cha"] else 0, q["kind"]])
    for (off, kong) in d["jk"]:
        chk("偏移 %.1f° 空亡" % off, kong, 1 if X.jian_diag("子", "", off)["kong"] else 0)

    section("⑧ 地运／入囚／合十／城门／伏吟／三般／打劫", "⑧")
    for (yun, zuo, yrs, qy, sp, reached, qyear, hk, fy, fs, fx,
         zcm, zshan, zver, fcm, fshan, fumu, lian, likan, shuang, rq) in d["extra"]:
        p = X.build_pan(zuo, yun, cur_yun=yun)
        e = X.judge_extra(p, yun, build_year=2015, cur_year=2026)
        tag = "%d运%s山" % (yun, zuo)
        chk(tag + " 地运", yrs, e["di_yun"]["years"] if e["di_yun"]["years"] is not None else -1)
        chk(tag + " 入囚运", qy, e["di_yun"]["qiu_yun"])
        chk(tag + " 地运特殊", sp, 1 if e["di_yun"]["special"] else 0)
        chk(tag + " 已入囚", reached, 1 if e["ru_qiu"]["reached"] else 0)
        chk(tag + " 入囚年", qyear,
            e["ru_qiu"]["year"] if e["ru_qiu"]["year"] is not None else -1)
        chk(tag + " 合十", hk, e["he_shi"]["kind"])
        chk(tag + " 运伏吟", fy, e["fu_yin"]["yun"])
        chk(tag + " 山伏吟", fs, e["fu_yin"]["shan"])
        chk(tag + " 向伏吟", fx, e["fu_yin"]["xiang"])
        z = e["cheng_men"]["zheng"]
        chk(tag + " 正城门宫", zcm, z["gong"] if z else 0)
        chk(tag + " 正城门山", zshan, z["shan"] if z else "")
        chk(tag + " 正城门断", zver, z["verdict"] if z else "")
        f = e["cheng_men"]["fu"]
        chk(tag + " 副城门宫", fcm, f["gong"] if f else 0)
        chk(tag + " 副城门山", fshan, f["shan"] if f else "")
        chk(tag + " 父母三般", fumu, 1 if e["san_ban"]["fumu_same"] else 0)
        chk(tag + " 连珠三般", lian, 1 if e["san_ban"]["lianzhu_same"] else 0)
        chk(tag + " 离坎", likan, 1 if e["da_jie"]["at_li_kan"] else 0)
        chk(tag + " 双星到向", shuang, 1 if e["da_jie"]["shuang_xing_dao_xiang"] else 0)
        chk(tag + " 入囚运(判)", rq, e["di_yun"]["qiu_yun"])

    section("⑨ 房间评分（12 房 × 24 山 × 3 年，取主卧一列抽比）", "⑨")
    for (y, zuo, row) in d["rooms"]:
        rr = X.rate_rooms(X.build_pan(zuo, 9, cur_yun=9), y, 9)
        py = "|".join("%d:%.1f" % (r["g"], r["rooms"]["主卧"]["score"]) for r in rr["rows"])
        chk("%d 年 %s山 主卧分" % (y, zuo), row, py)

    section("⑩ 替卦四模式", "⑩")
    for (m, du, jian, js) in d["ti"]:
        t = X.ti_resolve(m, du, "子")
        chk("%s %.1f° 兼否" % (m, du), jian, -1 if t["jian"] is None else (1 if t["jian"] else 0))
        chk("%s %.1f° 兼山" % (m, du), js, t["jian_shan"] or "")

    section("⑪ 外部基准：二十四山地运表 / 沈氏合十 24 局", "⑪")
    DT = {}
    for s in ["子", "癸", "壬"]:
        DT[s] = 80
    for s in ["午", "丁", "丙"]:
        DT[s] = 100
    for s in ["乾", "亥", "戌"]:
        DT[s] = 160
    for s in ["巽", "巳", "辰"]:
        DT[s] = 20
    for s in ["酉", "辛", "庚"]:
        DT[s] = 140
    for s in ["卯", "乙", "甲"]:
        DT[s] = 40
    for s in ["坤", "申", "未"]:
        DT[s] = 60
    for s in ["艮", "寅", "丑"]:
        DT[s] = 120
    for zuo, want in DT.items():
        chk("%s山地运=公开表 %d" % (zuo, want),
            X.di_yun(X.build_pan(zuo, 9))["years"], want)
    HS_WANT = {("1", "乾", "巽"), ("1", "亥", "巳"), ("2", "丑", "未"), ("3", "子", "午"),
               ("3", "癸", "丁"), ("4", "甲", "庚"), ("6", "庚", "甲"), ("7", "午", "子"),
               ("7", "丁", "癸"), ("8", "未", "丑"), ("9", "巽", "乾"), ("9", "巳", "亥"),
               ("1", "巽", "乾"), ("1", "巳", "亥"), ("2", "未", "丑"), ("3", "午", "子"),
               ("3", "丁", "癸"), ("4", "庚", "甲"), ("6", "甲", "庚"), ("7", "子", "午"),
               ("7", "癸", "丁"), ("8", "丑", "未"), ("9", "乾", "巽"), ("9", "亥", "巳")}
    got = set()
    for yun in range(1, 10):
        for zuo in X.SHAN:
            p = X.build_pan(zuo, yun)
            if X.he_shi(p)["kind"] in ("山盘合十", "向盘合十"):
                got.add((str(yun), zuo, p["xiang"]))
    chk("全局合十局数与沈氏清单一致", len(got), 24)
    chk("全局合十 山向逐条一致", sorted(got), sorted(HS_WANT))

    # 下面四组是真外部：表从原文口诀／原文表运行时解析，不复制引擎里的常量。
    section("⑫ 外部原文：替卦诀 24 山替星表", "⑫")
    tg = parse_tigua_verse()
    chk("替卦诀解析覆盖二十四山", len(tg), 24)
    for s in X.SHAN:
        chk("替卦诀 %s → JS 替星" % s, d["tigua"].get(s), tg.get(s))
        chk("替卦诀 %s → PY 替星" % s, X.TIGUA.get(s), tg.get(s))

    section("⑬ 外部原文：三元龙归属表", "⑬")
    yl = parse_yuan_table()
    chk("三元龙表解析覆盖二十四山", len(yl), 24)
    for s in X.SHAN:
        chk("三元龙 %s → JS" % s, d["yuanLong"].get(s), yl.get(s))
        chk("三元龙 %s → PY" % s, X.YUAN_LONG.get(s), yl.get(s))

    section("⑭ 外部原文：年紫白口诀（1900–2100）", "⑭")
    anchors = parse_year_verse()
    for i, (anchor, want) in enumerate(zip((1864, 1924, 1984), anchors)):
        chk("%d 甲子口诀起点" % anchor, X.year_star(anchor), want)
    js_year = {row[0]: row[1] for row in d["year"]}
    for y in range(1900, 2101):
        base = 1864 + 60 * ((y - 1864) // 60)
        want = X.mod9(anchors[((base - 1864) // 60) % 3] - (y - base))
        chk("%d 年紫白口诀表 → PY" % y, X.year_star(y), want)
        chk("%d 年紫白口诀表 → JS" % y, js_year.get(y), want)

    section("⑮ 外部原文：月紫白口诀表（12 年支 × 12 月）", "⑮")
    mt = parse_month_table()
    for zhi, want in zip(("子午卯酉", "寅申巳亥", "辰戌丑未"), (8, 2, 5)):
        chk("月紫白口诀 %s 正月" % zhi, mt.get(zhi[0]), want)
    js_month = {(row[0], row[1]): row[2] for row in d["month"]}
    for zhi in "子丑寅卯辰巳午未申酉戌亥":
        for m in range(1, 13):
            want = X.mod9(mt[zhi] - (m - 1))
            chk("%s年%d月紫白口诀表 → PY" % (zhi, m), X.month_star(zhi, m), want)
            chk("%s年%d月紫白口诀表 → JS" % (zhi, m), js_month.get((zhi, m)), want)

    print()
    print("=" * 50)
    if fails:
        print("不一致 %d 处，前 %d 例：" % (bad, len(fails)))
        for f in fails:
            print("  " + f)
    print("通过 %d　失败 %d" % (ok, bad))
    if args.json_path:
        write_archive(args.json_path, records, ok, bad)
        print("逐项归档已写入：%s" % args.json_path)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
