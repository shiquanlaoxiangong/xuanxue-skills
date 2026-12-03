/* 玄空飞星排盘引擎（JS 版）
 *
 * 本文件与 xuankong.py 是同一套算法的两份实现。任何一方的改动都必须
 * 通过 scripts/verify_js.py 的 216 盘逐格比对，否则两边会悄悄分叉。
 *
 * 无 DOM 依赖，既可被 node require（机检用），也可被 kaipan.py 内联进页面。
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.XK = factory();
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /* ---------------------------------------------------------- 基础常量 */
  // 二十四山，自子起顺时针，每山 15°
  const SHAN = ["子", "癸", "丑", "艮", "寅", "甲", "卯", "乙",
                "辰", "巽", "巳", "丙", "午", "丁", "未", "坤",
                "申", "庚", "酉", "辛", "戌", "乾", "亥", "壬"];

  const SHAN_CENTER = {};
  SHAN.forEach((s, i) => { SHAN_CENTER[s] = (i * 15) % 360; });

  const GUA_OF_SHAN = {};
  [["壬子癸", 1], ["丑艮寅", 8], ["甲卯乙", 3], ["辰巽巳", 4],
   ["丙午丁", 9], ["未坤申", 2], ["庚酉辛", 7], ["戌乾亥", 6]]
    .forEach(([t, g]) => { for (const c of t) GUA_OF_SHAN[c] = g; });

  const YUAN_LONG = {};
  ["壬子癸", "丑艮寅", "甲卯乙", "辰巽巳",
   "丙午丁", "未坤申", "庚酉辛", "戌乾亥"].forEach(t => {
    YUAN_LONG[t[0]] = "地"; YUAN_LONG[t[1]] = "天"; YUAN_LONG[t[2]] = "人";
  });

  const YANG_SHAN = new Set(("乾坤艮巽甲庚壬丙寅申巳亥").split(""));

  const GONG_NAME = { 1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中",
                      6: "乾", 7: "兑", 8: "艮", 9: "离" };
  const GONG_SHAN = { 1: "壬子癸", 2: "未坤申", 3: "甲卯乙", 4: "辰巽巳",
                      5: "", 6: "戌乾亥", 7: "庚酉辛", 8: "丑艮寅", 9: "丙午丁" };
  const GONG_DIR = { 1: "正北", 2: "西南", 3: "正东", 4: "东南", 5: "中宫",
                     6: "西北", 7: "正西", 8: "东北", 9: "正南" };

  // 飞星路径：中 → 乾 → 兑 → 艮 → 离 → 坎 → 坤 → 震 → 巽
  const FLY_PATH = [5, 6, 7, 8, 9, 1, 2, 3, 4];
  // 九宫布局（上南下北、左东右西）
  const GRID = [[4, 9, 2], [3, 5, 7], [8, 1, 6]];

  const STAR_NAME = { 1: "一白贪狼", 2: "二黑巨门", 3: "三碧禄存", 4: "四绿文曲",
                      5: "五黄廉贞", 6: "六白武曲", 7: "七赤破军", 8: "八白左辅",
                      9: "九紫右弼" };
  const STAR_WX = { 1: "水", 2: "土", 3: "木", 4: "木", 5: "土",
                    6: "金", 7: "金", 8: "土", 9: "火" };
  const STAR_COLOR = { 1: "白", 2: "黑", 3: "碧", 4: "绿", 5: "黄",
                       6: "白", 7: "赤", 8: "白", 9: "紫" };

  // 替卦诀
  const TIGUA = {};
  [["子癸甲申", 1], ["壬卯乙未坤", 2], ["乾亥辰巽巳戌", 6],
   ["酉辛丑艮丙", 7], ["寅午庚丁", 9]].forEach(([t, v]) => {
    for (const c of t) TIGUA[c] = v;
  });

  const YUN_START = { 1: 1864, 2: 1884, 3: 1904, 4: 1924, 5: 1944,
                      6: 1964, 7: 1984, 8: 2004, 9: 2024 };
  const SAN_YUAN = { 1: "上元", 2: "上元", 3: "上元", 4: "中元", 5: "中元",
                     6: "中元", 7: "下元", 8: "下元", 9: "下元" };

  const ZHI_LIST = "子丑寅卯辰巳午未申酉戌亥".split("");
  const SAN_SHA = {
    "寅": ["亥", "子", "丑"], "午": ["亥", "子", "丑"], "戌": ["亥", "子", "丑"],
    "申": ["巳", "午", "未"], "子": ["巳", "午", "未"], "辰": ["巳", "午", "未"],
    "巳": ["寅", "卯", "辰"], "酉": ["寅", "卯", "辰"], "丑": ["寅", "卯", "辰"],
    "亥": ["申", "酉", "戌"], "卯": ["申", "酉", "戌"], "未": ["申", "酉", "戌"],
  };

  /* ---------------------------------------------------------- 工具 */
  const mod9 = n => ((n - 1) % 9 + 9) % 9 + 1;

  function fly(center, shun) {
    const step = shun ? 1 : -1, out = {};
    FLY_PATH.forEach((g, i) => { out[g] = mod9(center + step * i); });
    return out;
  }

  const yangOf = s => YANG_SHAN.has(s);

  function sameYuanShan(gong, yuan) {
    for (const s of (GONG_SHAN[gong] || "")) if (YUAN_LONG[s] === yuan) return s;
    return null;
  }

  function opposite(shan) {
    const i = SHAN.indexOf(shan);
    return SHAN[(i + 12) % 24];
  }

  /** 度数 → {shan, off, jian, jianShan, xiang}  坐山度数
   *  thr 为起兼向的阈值（度）。默认 4.5（宽派），传 3.0 为严派。见 tiResolve。 */
  function shanByDegree(du, thr) {
    thr = (thr == null) ? 4.5 : thr;
    du = ((du % 360) + 360) % 360;
    const idx = Math.floor(((du + 7.5) % 360) / 15);
    const shan = SHAN[idx];
    const off = ((du - SHAN_CENTER[shan] + 180) % 360 + 360) % 360 - 180;
    const jian = Math.abs(off) > thr;
    const jianShan = !jian ? "" :
      (off > 0 ? SHAN[(idx + 1) % 24] : SHAN[(idx - 1 + 24) % 24]);
    return { shan: shan, off: off, jian: jian, jianShan: jianShan,
             xiang: opposite(shan), du: du };
  }

  /* ---------------------------------------------------------- 兼向可用性
   * 三道闸：出卦 / 阴阳差错 / 空亡。三条全过才叫「一家骨肉」，可用。
   *
   * 机检结果（48 种兼法里 16 种过闸）：
   *   每宫三山是「地元—天元—人元」。四正宫（坎震离兑）地阳天阴人阴，
   *   四隅宫（艮巽坤乾）地阴天阳人阳。故同宫只有「地元↔天元」一阴一阳，
   *   人元与两侧邻山必然同阴阳 —— 结论：人元八山永不可兼。
   */
  const SHAN_GONG = {};
  Object.keys(GONG_SHAN).forEach(g => {
    for (const s of GONG_SHAN[g]) SHAN_GONG[s] = +g;
  });

  function jianQual(shan, jianShan, off) {
    const kong = (off !== undefined && off !== null) && Math.abs(off) > 7.0;
    if (!jianShan) {
      const notes = [];
      if (kong) notes.push("偏差 " + off.toFixed(1) + "°，贴近山界 ±7.5°，属空亡，不宜下盘");
      return { ok: !kong, chu: false, cha: false, kong: kong,
               kind: kong ? "空亡" : "下卦", notes: notes };
    }
    const g1 = SHAN_GONG[shan], g2 = SHAN_GONG[jianShan];
    const chu = g1 !== g2;
    const yang = yangOf(shan);
    const cha = yang === yangOf(jianShan);
    const notes = [];
    if (chu) notes.push("出卦：" + shan + " 在" + GONG_NAME[g1] + "宫、" +
      jianShan + " 在" + GONG_NAME[g2] + "宫，跨卦兼");
    if (cha) notes.push("阴阳差错：" + shan + "、" + jianShan + " 同为" +
      (yang ? "阳" : "阴") + "山");
    if (kong) notes.push("偏差 " + off.toFixed(1) + "°，贴近山界，兼而近空亡");
    const ok = !(chu || cha || kong);
    if (ok) notes.push("一家骨肉：" + shan + "兼" + jianShan + "，同宫、一阴一阳，此兼可用于实践");
    const kind = ok ? "可用" :
      [["出卦", chu], ["差错", cha], ["空亡", kong]]
        .filter(x => x[1]).map(x => x[0]).join("+");
    return { ok: ok, chu: chu, cha: cha, kong: kong, kind: kind, notes: notes };
  }

  function yunOfYear(year) {
    let y = year;
    if (y < 1864 || y > 2043) y = 1864 + (((y - 1864) % 180) + 180) % 180;
    return Math.floor((y - 1864) / 20) + 1;
  }
  const yearRange = yun => [YUN_START[yun], YUN_START[yun] + 19];

  function yearStar(year) { return mod9(7 - (year - 1984)); }

  function yearGZ(year) {
    const i = ((year - 1984) % 60 + 60) % 60;
    return "甲乙丙丁戊己庚辛壬癸"[i % 10] + ZHI_LIST[i % 12];
  }

  function monthStar(yearZhi, monthNo) {
    const start = "子午卯酉".includes(yearZhi) ? 8
                : "寅申巳亥".includes(yearZhi) ? 2 : 5;
    return mod9(start - (monthNo - 1));
  }

  /* ---------------------------------------------------------- 排盘 */
  /** 旺衰：星 star 在「当运 yun」下的级别 */
  function wangShuai(star, yun) {
    const d = ((star - yun) % 9 + 9) % 9;
    if (star === 5 && yun !== 5) return ["煞", "五黄"];
    if (d === 0) return ["旺", "当令"];
    if (d === 1) return ["生", "生气（未来之气）"];
    if (d === 8) return ["退", "退气（刚过）"];
    if (d === 7) return ["衰", "衰气"];
    if (d === 6) return ["死", "死气"];
    return ["煞", "煞气"];
  }

  function judgePattern(cells, yun, gZuo, gXiang) {
    const sz = cells[gZuo].shan, sx = cells[gZuo].xiang;
    const xz = cells[gXiang].shan, xx = cells[gXiang].xiang;
    if (sz === yun && xx === yun) return { key: "旺山旺向",
      desc: "当令山星到坐、当令向星到向，丁财两旺之局。须坐后实（山、高楼、厚墙）、向前空（水、明堂、开阔）。" };
    if (sx === yun && xz === yun) return { key: "上山下水",
      desc: "当令山星下水、当令向星上山，山水颠倒，主损丁破财。若外局恰为「坐空朝满」（后临水、前见山）反而合局，古称倒骑龙。" };
    if (sz === yun && sx === yun) return { key: "双星会坐",
      desc: "山向两旺星齐会坐宫，旺丁不旺财。坐后宜「山外有水」或后见水复见山，方免财气薄弱。" };
    if (xz === yun && xx === yun) return { key: "双星会向",
      desc: "山向两旺星齐会向宫，旺财而丁星下水。向前宜「水外有山」——明堂见水、水外见案山楼宇，则财丁兼收。" };
    return { key: "平局", desc: "当令星未成四正格局，须逐宫看山向星的旺衰与实地配合，不能一句话定全局。" };
  }

  /**
   * 排完整宅命盘
   * @param {string} zuo 坐山
   * @param {number} yun 立极元运 1-9
   * @param {object} opt {zuoDu, xiangDu, jian, curYun}
   */
  function buildPan(zuo, yun, opt) {
    opt = opt || {};
    if (SHAN.indexOf(zuo) < 0) throw new Error("坐山必须是二十四山之一");
    if (!(yun >= 1 && yun <= 9)) throw new Error("元运必须是 1-9");
    // 替卦模式优先于 jian 开关（模式是用户显式选择）
    let ti = null;
    if (opt.tiMode) {
      const duForTi = opt.zuoDu != null ? opt.zuoDu
        : (opt.xiangDu != null ? (opt.xiangDu + 180) % 360 : null);
      ti = tiResolve(opt.tiMode, duForTi, zuo);
      if (ti.jian != null) opt.jian = ti.jian;
    }
    const jian = !!opt.jian;
    const xiang = opposite(zuo);

    const yunPan = fly(yun, true);
    const yunAtZuo = yunPan[GUA_OF_SHAN[zuo]];
    const yunAtXiang = yunPan[GUA_OF_SHAN[xiang]];

    function pick(centerStar, yuan, benShan) {
      if (centerStar === 5) return [benShan, yangOf(benShan)];
      const base = sameYuanShan(centerStar, yuan) || benShan;
      return [base, yangOf(base)];
    }
    const [shanBase, shanShun] = pick(yunAtZuo, YUAN_LONG[zuo], zuo);
    const [xiangBase, xiangShun] = pick(yunAtXiang, YUAN_LONG[xiang], xiang);

    const shanIn = jian ? TIGUA[shanBase] : yunAtZuo;
    const xiangIn = jian ? TIGUA[xiangBase] : yunAtXiang;

    const tiNote = [];
    if (jian) {
      tiNote.push(shanIn !== yunAtZuo ? `山星 ${yunAtZuo}→${shanIn}（${shanBase} 替）`
                                      : `山星 ${shanIn} 不替`);
      tiNote.push(xiangIn !== yunAtXiang ? `向星 ${yunAtXiang}→${xiangIn}（${xiangBase} 替）`
                                        : `向星 ${xiangIn} 不替`);
    }

    const shanPan = fly(shanIn, shanShun);
    const xiangPan = fly(xiangIn, xiangShun);

    const cells = {};
    for (let g = 1; g <= 9; g++) {
      cells[g] = { gong: GONG_NAME[g], dir: GONG_DIR[g],
                   yun: yunPan[g], shan: shanPan[g], xiang: xiangPan[g] };
    }
    const gZuo = GUA_OF_SHAN[zuo], gXiang = GUA_OF_SHAN[xiang];

    function diag(du, uShan) {
      if (du == null) {
        return { ok: null, chu: null, cha: null, kong: null,
                 kind: "未定", notes: ["未给度数，空亡与兼山无法判"] };
      }
      const r = shanByDegree(du);
      if (r.shan !== uShan) {
        return { ok: null, chu: null, cha: null, kong: null, kind: "矛盾",
                 notes: ["度数 " + du + "° 落在" + r.shan + "山，与所给" + uShan + "山不符"] };
      }
      return jianQual(uShan, r.jianShan, r.off);
    }

    return {
      zuo: zuo, xiang: xiang, jian: jian, tiMode: opt.tiMode || null, ti: ti,
      zuoDu: opt.zuoDu == null ? null : opt.zuoDu,
      xiangDu: opt.xiangDu == null ? null : opt.xiangDu,
      tiNote: tiNote, yun: yun, curYun: opt.curYun || yun,
      jianDiag: {
        zuo: diag(opt.zuoDu == null ? null : opt.zuoDu, zuo),
        xiang: diag(opt.xiangDu == null ? null : opt.xiangDu, xiang),
      },
      yunStarZuo: yunAtZuo, yunStarXiang: yunAtXiang,
      shanIn: shanIn, xiangIn: xiangIn,
      shanShun: shanShun, xiangShun: xiangShun,
      shanBase: shanBase, xiangBase: xiangBase,
      cells: cells, gZuo: gZuo, gXiang: gXiang,
      pattern: judgePattern(cells, yun, gZuo, gXiang),
    };
  }

  /* ---------------------------------------------------------- 神煞 */
  function shenSha(year) {
    const gz = yearGZ(year), zhi = gz[1];
    const ys = yearStar(year);
    const ysPan = fly(ys, true);
    let wuHuang = 5;
    for (const g in ysPan) if (ysPan[g] === 5) wuHuang = +g;
    return {
      year: year, gz: gz, zhi: zhi, taiSui: zhi,
      suiPo: ZHI_LIST[(ZHI_LIST.indexOf(zhi) + 6) % 12],
      sanSha: SAN_SHA[zhi], yearStar: ys, yearPan: ysPan,
      wuHuangGong: wuHuang, wuHuangDir: GONG_DIR[wuHuang],
      monthStar: monthStar(zhi, 1),
    };
  }

  /* ---------------------------------------------------------- 主客生克 */
  const SHENG_WX = { "木": "火", "火": "土", "土": "金", "金": "水", "水": "木" };
  const KE_WX = { "木": "土", "土": "水", "水": "火", "火": "金", "金": "木" };

  /** guest 对 host 的作用：返回 [关系, 说明] */
  function shengKe(guest, host) {
    const g = STAR_WX[guest], h = STAR_WX[host];
    if (g === h) return ["同气", `${g}见${h}，同类相叠`];
    if (SHENG_WX[g] === h) return ["生入", `${g}生${h}，外来之气助本宫`];
    if (SHENG_WX[h] === g) return ["生出", `本宫${h}生外来${g}，气往外泄`];
    if (KE_WX[g] === h) return ["克入", `${g}克${h}，外来之气制本宫`];
    return ["克出", `本宫${h}克外来${g}，本宫反制客星`];
  }

  /**
   * 流年星（客）作用到原局星（主）后的档位。
   * 核心：同一个「克入」，主星旺则吉气受伤，主星衰则凶星受制——处置相反。
   */
  function liunianJudge(star, ys, curYun) {
    const [rel, why] = shengKe(ys, star);
    const ws = wangShuai(star, curYun)[0];
    if (ws === "旺" || ws === "生") {
      if (rel === "同气" || rel === "生入") return [rel, why, "催旺", "本年最宜用此方"];
      if (rel === "克入") return [rel, why, "受制", "吉气受制，可用但忌动土"];
      if (rel === "克出") return [rel, why, "无碍", "主能制客，不受干扰"];
      return [rel, why, "耗", "吉气耗泄，力减"];
    }
    if (ws === "死" || ws === "煞") {
      if (rel === "同气") return [rel, why, "加重", "凶气加倍，宜压宜静"];
      if (rel === "生入") return [rel, why, "暂解", "一年之助，勿作长计"];
      if (rel === "克入") return [rel, why, "反制", "凶星受制，反为略解"];
      if (rel === "克出") return [rel, why, "耗", "力不足而强克，自伤"];
      return [rel, why, "中平", ""];
    }
    if (rel === "同气" || rel === "生入") return [rel, why, "中平", ""];
    return [rel, why, "中平", ""];
  }

  const LV_ORDER = ["催旺", "无碍", "暂解", "反制", "中平", "受制", "耗", "加重"];

  /* ---------------------------------------------------------- 两星组合 */
  const BAD_COMBO = {
    "2|5": ["二五交加", "病符会五黄，古称「二五交加必损主」。忌卧室、忌厨房、忌动土修造；宜作储物、卫浴等压凶之处，或长年安静不用。"],
    "5|9": ["紫黄毒药", "九紫火生五黄土，火土燥烈。忌久坐、忌卧室；宜静，可置金属器（铜）泄土。"],
    "3|7": ["三七斗牛", "金木相战，主口舌、官非、争斗，重则伤损。忌卧室、忌主通道；宜作储物或减少活动。"],
    "6|7": ["六七交剑", "两金相击，主口舌、金属之伤、呼吸系统。忌卧室与厨房相邻。"],
    "7|9": ["七九回禄", "火克金，主火险、肺与口舌。忌堆放易燃物、忌厨房。"],
    "2|3": ["二三斗牛", "木克土，婆媳不和、家人争执、肠胃病。忌主卧。"],
    "5|7": ["五七相会", "土生金而金泄土，主毒疮、意外。忌动土。"],
    "3|3": ["双三碧", "是非重叠，主官非口舌、集体争执。忌作门厅与会客、忌摆大片绿植。"],
  };
  const GOOD_COMBO = {
    "1|6": ["一六共宗", "金水相生，主贵人、决断、文书与权柄。宜书房、决策之位。"],
    "1|4": ["一四同宫", "水生木，第一文昌。主考试、文名、创作。宜书房、子女房。"],
    "4|9": ["四九为友", "木生火，主文明、名气、文艺。宜书房、会客。"],
    "6|8": ["六八相生", "土生金，主富贵、置业、稳重。宜客厅、主卧。"],
    "8|9": ["八九婚喜", "火生土，紫白相会。主婚喜、添丁、喜庆。宜婚房、客厅。"],
    "1|9": ["一九合十", "水火既济，主名声、缘分、文书喜庆并见。"],
    "2|8": ["二八合十", "土土比和，主置业安稳，亦须防病符与财土过重。"],
  };

  function comboOf(a, b) {
    const k = Math.min(a, b) + "|" + Math.max(a, b);
    if (a === b && a === 5) return ["凶", "双五黄", "五黄重叠，大凶。此宫宜空、宜静，全年不动作最佳。"];
    if (a === b && a === 2) return ["凶", "双二黑", "病符重叠，纯阴。忌主卧、忌产妇房。"];
    if (BAD_COMBO[k]) return ["凶", BAD_COMBO[k][0], BAD_COMBO[k][1]];
    if (GOOD_COMBO[k]) return ["吉", GOOD_COMBO[k][0], GOOD_COMBO[k][1]];
    if (a === 5 || b === 5) {
      const o = a === 5 ? b : a;
      return ["凶", `五黄会${STAR_COLOR[o]}`, `五黄与 ${o}${STAR_COLOR[o]} 同宫，土${STAR_WX[o]}之气加重，宜静宜空，忌动土与久坐。`];
    }
    return ["平", "", ""];
  }

  /* ---------------------------------------------------------- 颜色适配 */
  /* 规则来源：五行配五色（通行法）+ 「旺宜本气、衰宜泄克」的处置原则。
     每条都属【通行法·派生】，非古法明文，见 references/07。 */
  const COLOR_SET = {
    1: { main: "黑·蓝·灰", boost: ["白", "银", "金"], avoid: ["黄", "褐", "咖啡"],
         why: "一白属水。金生水，故白金系能扶之；土克水，黄褐系反压其气。" },
    2: { main: "黄·褐·咖啡", boost: ["白", "银", "金"], avoid: ["红", "紫", "橙"],
         why: "二黑属土，为病符。金泄土可减其病气；火生土、土助土，红紫黄褐皆加重。" },
    3: { main: "绿·青", boost: ["红", "橙", "紫"], avoid: ["绿", "青", "蓝", "黑"],
         why: "三碧属木，主是非。火泄木可解；水木生扶则争执更盛。" },
    4: { main: "绿·翠", boost: ["蓝", "黑", "灰"], avoid: ["白", "银", "金"],
         why: "四绿属木，为文昌。水润木则文思畅；金克木则伤文昌，忌大片金属白。" },
    5: { main: "黄·土", boost: ["白", "银", "金", "灰"], avoid: ["红", "紫", "黄", "褐"],
         why: "五黄属土，为戊己大煞。金泄土是唯一可用之法；火生土、土助土皆火上浇油。" },
    6: { main: "白·银", boost: ["黄", "褐", "米"], avoid: ["红", "紫", "橙"],
         why: "六白属金，主权威。土生金可扶；火克金则损其贵气。" },
    7: { main: "赤·红", boost: ["蓝", "黑", "灰"], avoid: ["红", "紫", "橙"],
         why: "七赤属金，主口舌。水泄金可缓；火旺则克金生灾，红紫助火不宜。" },
    8: { main: "米·白·浅黄", boost: ["红", "橙", "紫"], avoid: ["绿", "青"],
         why: "八白属土，为财星。火生土可催财；木克土则财源受制。" },
    9: { main: "紫·红·橙", boost: ["绿", "青"], avoid: ["黑", "蓝", "灰"],
         why: "九紫属火，主喜庆。木生火可催；水克火则喜气受折，黑蓝过多不宜。" },
  };

  const TABOO = {
    1: ["忌厕所、洗衣房压此方（水浊则智气不清）", "忌大片黄褐土色堆积"],
    2: ["忌作主卧、病人房、产妇房", "忌红紫暖色与黄褐大地毯加重土气", "忌动土修造"],
    3: ["忌摆大型绿植、绿色墙面（助其是非之气）", "忌作主卧与主通道"],
    4: ["忌大片金属、镜面、白钢（金克木伤文昌）", "忌作厨房、卫生间"],
    5: ["忌一切动土、钻孔、敲打、修造", "忌红紫与鲜黄（火生土、土助土）", "忌久坐久卧、忌作卧室厨房"],
    6: ["忌红紫橙（火克金，损权威）", "忌杂物堆积压塞（金被埋）"],
    7: ["忌红色系与尖锐金属器物", "忌作餐桌对门、久谈之地（助口舌）"],
    8: ["忌大片绿植与绿色墙面（木克土，财受制）", "忌地面低洼积水"],
    9: ["忌大面积黑蓝灰（水克火）", "忌作厨房（火过旺则燥）", "忌卧室满铺红紫（火亢不眠）"],
  };

  /** 单宫颜色与禁忌建议。level 为原局组合吉凶，lvYear 为流年档位。 */
  function colorAdvice(shan, xiang, curYun, ysG, hasYear) {
    const wsS = wangShuai(shan, curYun)[0];
    const wsX = wangShuai(xiang, curYun)[0];
    const [kind, cname] = comboOf(shan, xiang);
    const out = { kind: kind, combo: cname, lines: [], taboo: [], chips: [] };

    // 主色：取本宫两星中较旺者对应用色；两星皆衰则以山星为准
    const lead = (wsS === "旺" || wsS === "生") ? shan : (wsX === "旺" || wsX === "生") ? xiang : shan;
    const cs = COLOR_SET[lead];
    out.chips.push({ t: "主色", v: cs.main, k: "main" });

    // 五黄在宫中最优先
    if (shan === 5 || xiang === 5) {
      const c5 = COLOR_SET[5];
      // 色块只放颜色名，理由走 lines；否则「（金泄土）」会被当成一个颜色名渲染出来
      out.chips = [{ t: "宜", v: "白·银·灰", k: "boost" },
                   { t: "忌", v: "红·紫·黄", k: "avoid" }];
      out.lines.push("本宫有五黄，" + c5.why + "以金属色、白灰系泄之为上，切忌红黄紫。");
      out.taboo.push(...TABOO[5]);
    } else if (kind === "凶") {
      // 凶格：取「泄」两星之气的一族
      const g = starColorPlan(shan, xiang, curYun);
      out.chips = [{ t: "宜", v: g.boost, k: "boost" }, { t: "忌", v: g.avoid, k: "avoid" }];
      out.lines.push(`【${cname}】` + g.why);
    } else if (wsS === "旺" || wsS === "生" || wsX === "旺" || wsX === "生") {
      out.chips = [{ t: "催旺色", v: cs.main, k: "main" },
                   { t: "辅色", v: cs.boost.join("·"), k: "boost" },
                   { t: "忌", v: cs.avoid.join("·"), k: "avoid" }];
      out.lines.push(`当令之气在此，用本气色「${cs.main}」直接催动最省力。` + cs.why);
    } else {
      const c2 = COLOR_SET[xiang];
      out.chips = [{ t: "宜", v: c2.boost.join("·"), k: "boost" },
                   { t: "忌", v: c2.avoid.slice(0, 2).join("·"), k: "avoid" }];
      out.lines.push("本宫两星皆已过气，不必催。宜用泄其气的颜色使安静，不作久居。");
    }

    if (hasYear) {
      const jd = liunianJudge(shan, ysG, curYun);
      const jd2 = liunianJudge(xiang, ysG, curYun);
      out.yearLv = jd2[2] === "催旺" || uniqRank(jd[2]) <= uniqRank(jd2[2]) ? jd[2] : jd2[2];
      const act = LV_ACT[out.yearLv];
      if (act) out.lines.push(`本年（${ysG}${STAR_COLOR[ysG]}到）：${act}`);
      if (out.yearLv === "加重" || out.yearLv === "催旺" || out.yearLv === "受制") {
        out.taboo.push(...TABOO[ysG].slice(0, 1));
      }
    }

    const seen = new Set();
    out.taboo = out.taboo.filter(t => (seen.has(t) ? false : (seen.add(t), true)));
    TABOO[shan].forEach(t => { if (out.taboo.length < 4 && !out.taboo.includes(t)) out.taboo.push(t); });
    out.taboo = out.taboo.slice(0, 4);
    out.main = cs.main;
    return out;
  }

  const LV_ACT = {
    "催旺": "流年之气助旺本宫，可用本气色催动，本年此方最宜用。",
    "受制": "吉气受阻，本年可用但不宜在此方动土，勿用克本宫之色。",
    "暂解": "得一年之助，可暂用；勿据此做长期安排。",
    "加重": "凶气被叠，本年此方宜压宜静；以泄气色（金白系）压之，忌助其气。",
    "反制": "凶星反被制住，本年此方略可舒缓，但仍非吉位。",
    "无碍": "本宫能制外来之气，不受干扰，维持原样即可。",
    "耗": "吉气略泄，力减但不伤，不必特别处理。",
    "中平": "本年无特殊加减。",
  };
  const RANK = { "催旺": 0, "无碍": 1, "暂解": 2, "反制": 3, "中平": 4, "耗": 5, "受制": 6, "加重": 7 };
  const uniqRank = lv => (RANK[lv] == null ? 9 : RANK[lv]);

  /** 两星组合为凶时，取「泄」为主的配色方案 */
  function starColorPlan(shan, xiang, curYun) {
    // 凶星优先：2/5/3/7
    const bad = [shan, xiang].filter(s => [2, 3, 5, 7].includes(s));
    const s = bad.length ? bad[0] : shan;
    const cs = COLOR_SET[s];
    return { boost: cs.boost.join("·"), avoid: cs.avoid.slice(0, 2).join("·"),
             why: `本宫组合偏凶，主气在${s}${STAR_COLOR[s]}。` + cs.why };
  }

  /* ---------------------------------------------------------- 替卦四模式 */
  /* 网上主流排盘都把这处分歧做成开关：偏 4° 时宽派起替卦、严派仍是下卦，
     盘面可能整盘不同。写死一个值等于替用户做了师承选择。 */
  const TI_THR = { loose: 4.5, strict: 3.0 };
  const TI_MODES = ["loose", "strict", "xiagua", "tigua"];

  function tiResolve(mode, du, shan) {
    mode = mode || "loose";
    if (TI_MODES.indexOf(mode) < 0) throw new Error("替卦模式只能是 loose/strict/xiagua/tigua");
    const thr0 = TI_THR[mode] == null ? null : TI_THR[mode];
    if (du == null) {
      return { mode: mode, thr: thr0, jian: null, jianShan: "", off: null,
               kind: "未定", note: "未给度数，替卦无法判" };
    }
    du = ((du % 360) + 360) % 360;
    let r = shanByDegree(du);
    // 容错：调用方常把「向首度数」直接传进来。落在对宫山时自动折回坐山侧。
    if (r.shan !== shan && r.shan === opposite(shan)) {
      du = (du + 180) % 360;
      r = shanByDegree(du);
    }
    if (r.shan !== shan) {
      return { mode: mode, thr: thr0, jian: null, jianShan: "", off: r.off,
               kind: "矛盾",
               note: "度数 " + du.toFixed(1) + "° 落在" + r.shan + "山，与所给" + shan + "山不符" };
    }
    const idx = SHAN.indexOf(shan);
    if (mode === "xiagua") {
      return { mode: mode, thr: null, jian: false, jianShan: "", off: r.off,
               kind: "强制下卦",
               note: "强制下卦：偏 " + r.off.toFixed(1) + "°，仍按下卦起盘" };
    }
    if (mode === "tigua") {
      let js2 = r.jianShan;
      if (!js2) js2 = r.off >= 0 ? SHAN[(idx + 1) % 24] : SHAN[(idx - 1 + 24) % 24];
      let note = "强制替卦：偏 " + r.off.toFixed(1) + "°，按兼" + js2 + "起盘";
      if (Math.abs(r.off) < 0.05) {
        note += "（度数为山心正中，无邻可兼，此处默认兼顺时针一侧，须人工确认）";
      }
      return { mode: mode, thr: null, jian: true, jianShan: js2, off: r.off,
               kind: "强制替卦", note: note };
    }
    const thr = TI_THR[mode];
    const jian = Math.abs(r.off) > thr;
    const sg = r.off > 0 ? "+" : "";
    return { mode: mode, thr: thr, jian: jian, jianShan: jian ? r.jianShan : "",
             off: r.off, kind: jian ? "替卦" : "下卦",
             note: "偏 " + sg + r.off.toFixed(1) + "°，阈值 ±" + thr.toFixed(1) +
                   "° → " + (jian ? "替卦" : "下卦") };
  }

  /* ---------------------------------------------------------- 地运与入囚 */
  /* 沈氏：「令星入囚者，向上之令星，流布至于中宫是也。」地运以向星入中之运为断。
     机检：与公开二十四山地运表在 24 山 × 9 运 = 216 条上完全一致。 */
  function diYun(pan) {
    const yun = pan.yun, xi = pan.xiangIn;
    const d = ((xi - yun) % 9 + 9) % 9;
    if (d === 0) {
      // 只有替卦会走到这里（下卦的向星入中之数取自运盘，立极星只在中宫）。
      return { years: null, qiuYun: xi, special: true, immediate: true,
               note: "向星入中之数 " + xi + " 正等于立极运（替卦换数所致）。令星入中为囚，" +
                     "本宅当运即囚、地运不出一运；古法未列替卦地运表，此条按「令星入中为囚」推，标为待核" };
    }
    return { years: d * 20, qiuYun: xi, special: false, immediate: false,
             note: "向星 " + xi + " 入中 → " + xi + " 运入囚，跨 " + d + " 运 × 20 年" };
  }

  function ruQiu(pan, curYun, buildYear, curYear) {
    const dy = diYun(pan);
    const cur = curYun || pan.curYun || pan.yun;
    const qy = dy.qiuYun;
    let year = null, reached, note = dy.note;
    if (buildYear != null && dy.years != null) {
      year = buildYear + dy.years;
      reached = (curYear != null) && (curYear >= year);
      if (curYear == null) {
        note += "；未给当前年份，入囚与否按元运近似";
        reached = (((cur - pan.yun) % 9 + 9) % 9) >= (((qy - pan.yun) % 9 + 9) % 9);
      }
    } else {
      reached = (((cur - pan.yun) % 9 + 9) % 9) >= (((qy - pan.yun) % 9 + 9) % 9);
    }
    return { years: dy.years, qiuYun: qy, special: dy.special,
             reached: !!reached, year: year, note: note };
  }

  /* ---------------------------------------------------------- 合十 */
  /* 山盘合十主旺丁、向盘合十主旺财；对宫合十力弱。
     机检：全局合十共 24 局，与《沈氏玄空学》所列 24 山向逐条吻合。 */
  function heShi(pan) {
    const c = pan.cells;
    let shanQ = true, xiangQ = true;
    for (let g = 1; g <= 9; g++) {
      if (c[g].shan + c[g].yun !== 10) shanQ = false;
      if (c[g].xiang + c[g].yun !== 10) xiangQ = false;
    }
    const gz = pan.gZuo, gx = pan.gXiang;
    const dui = (c[gz].yun + c[gx].yun === 10) &&
                (c[gz].shan + c[gx].xiang === 10) &&
                (c[gz].xiang + c[gx].shan === 10);
    const kind = shanQ ? "山盘合十" : xiangQ ? "向盘合十" : dui ? "对宫合十" : "";
    let note = {
      "山盘合十": "九宫山星与运星全合十，通气主旺丁，宜居家。",
      "向盘合十": "九宫向星与运星全合十，通气主旺财，宜商用。",
      "对宫合十": "坐向两宫运星及山向星交叉合十，通气但力较全局合十为弱。",
      "": "本盘不构成合十。",
    }[kind];
    if (kind === "对宫合十" && pan.yun === 5) {
      note = "五运运盘即元旦盘，对宫本皆合十，故此象在五运无区分度，只是通例，不能当吉格加分。";
    }
    return { shanQuan: shanQ, xiangQuan: xiangQ, duiGong: dui, kind: kind, note: note };
  }

  /* ---------------------------------------------------------- 城门诀 */
  const GONG_NEIGHBOR = { 1: [6, 8], 2: [9, 7], 3: [8, 4], 4: [3, 9],
                          5: [], 6: [7, 1], 7: [2, 6], 8: [1, 3], 9: [4, 2] };

  function chengMen(pan, curYun) {
    const cur = curYun || pan.curYun || pan.yun;
    const gx = pan.gXiang;
    const yuan = YUAN_LONG[pan.xiang];
    const c = pan.cells;

    function one(g) {
      const s = sameYuanShan(g, yuan);
      const yw = wangShuai(c[g].yun, cur)[0];
      const xw = wangShuai(c[g].xiang, cur)[0];
      const live = (yw === "旺" || yw === "生") || (xw === "旺" || xw === "生");
      return { gong: g, gongName: GONG_NAME[g], shan: s || "",
               yunStar: c[g].yun, xiangStar: c[g].xiang,
               yunWs: yw, xiangWs: xw,
               verdict: live ? "可开可纳" : "宜闭宜实",
               why: "运星" + yw + "、向星" + xw + "，" +
                    (live ? "有旺生之气，可补向首之不足" : "皆衰死，此门开之无益，宜闭宜实") };
    }

    let zheng = null, fu = null;
    GONG_NEIGHBOR[gx].forEach(function (g) {
      if (Math.abs(g - gx) === 5) zheng = one(g); else fu = one(g);
    });
    return { zheng: zheng, fu: fu,
             note: "城门取「与向首同元龙」之山（" + yuan + "元龙）。各家取山不一，此说须注明。" };
  }

  /* ---------------------------------------------------------- 伏吟反吟 */
  function fuYin(pan) {
    const yuan = fly(5, true);
    const c = pan.cells;
    const kindOf = function (key) {
      let fuOk = true, fanOk = true;
      for (let g = 1; g <= 9; g++) {
        if (c[g][key] !== yuan[g]) fuOk = false;
        if (c[g][key] + yuan[g] !== 10) fanOk = false;
      }
      return fuOk ? "伏吟" : fanOk ? "反吟" : "";
    };
    return { yun: kindOf("yun"), shan: kindOf("shan"), xiang: kindOf("xiang") };
  }

  /* ---------------------------------------------------------- 三般卦 / 打劫 事实 */
  function sanBanFacts(pan) {
    const trio = [pan.yun, pan.shanIn, pan.xiangIn];
    const g147 = { 1: "一四七", 2: "二五八", 3: "三六九" };
    const g123 = { 1: "一二三", 2: "四五六", 3: "七八九" };
    const f147 = n => g147[(n - 1) % 3 + 1];
    const f123 = n => g123[Math.floor((n - 1) / 3) + 1];
    const uniq = arr => arr.filter((v, i) => arr.indexOf(v) === i);
    return { trio: trio,
             fumu: trio.map(f147), lianzhu: trio.map(f123),
             fumuSame: uniq(trio.map(f147)).length === 1,
             lianzhuSame: uniq(trio.map(f123)).length === 1,
             note: "仅列入中三数所属之组；是否构成三般卦须按师承判，本工具不断。" };
  }

  function daJieFacts(pan) {
    const gx = pan.gXiang, c = pan.cells;
    return { xiangGong: gx, xiangGongName: GONG_NAME[gx],
             atLiKan: gx === 9 || gx === 1,
             shuangXingDaoXiang: (c[gx].shan === pan.yun && c[gx].xiang === pan.yun),
             trio: sanBanFacts(pan).trio,
             note: "条件：①向首在离或坎宫 ②入中三星成父母三般 ③双星到向。" +
                   "三项齐备亦须峦头配合，且此局各派争议极大，本工具只列条件。" };
  }

  function judgeExtra(pan, curYun, buildYear, curYear) {
    const cur = curYun || pan.curYun || pan.yun;
    return { diYun: diYun(pan),
             ruQiu: ruQiu(pan, cur, buildYear, curYear),
             heShi: heShi(pan),
             chengMen: chengMen(pan, cur),
             fuYin: fuYin(pan),
             sanBan: sanBanFacts(pan),
             daJie: daJieFacts(pan) };
  }

  /* ---------------------------------------------------------- 房间评分 */
  /* ⚠️ 本段是【今人·本技能自订】，非古法，权重见 references/08。 */
  const WS_SCORE = { "旺": 34, "生": 26, "退": 2, "衰": -8, "死": -16, "煞": -24 };
  const COMBO_SCORE = { "吉": 16, "平": 0, "凶": -20 };
  const YEAR_SCORE = { "催旺": 12, "无碍": 2, "中平": 0, "暂解": 2, "反制": 4,
                       "耗": -4, "受制": -8, "加重": -16 };
  const ROOMS = [
    ["主卧", 0.45, 0.15, 0.20, 1.0, false],
    ["次卧", 0.42, 0.15, 0.20, 0.9, false],
    ["儿童房", 0.42, 0.12, 0.20, 1.0, false],
    ["书房", 0.35, 0.20, 0.25, 0.8, false],
    ["客厅", 0.20, 0.35, 0.20, 0.7, false],
    ["餐厅", 0.15, 0.32, 0.20, 0.7, false],
    ["厨房", 0.20, 0.20, 0.30, 1.0, false],
    ["大门", 0.20, 0.40, 0.20, 0.8, false],
    ["阳台", 0.12, 0.26, 0.12, 0.5, false],
    ["神位", 0.30, 0.30, 0.25, 1.0, false],
    ["卫生间", 0.06, 0.06, 0.10, 0.3, true],
    ["储物间", 0.05, 0.05, 0.06, 0.3, true],
  ];
  const COMBO_BAD = { "5|5": 1, "2|2": 1, "3|3": 1, "2|5": 1, "5|9": 1,
                      "3|7": 1, "6|7": 1, "7|9": 1, "2|3": 1, "5|7": 1 };
  const COMBO_GOOD = { "1|6": 1, "1|4": 1, "4|9": 1, "6|8": 1, "8|9": 1,
                       "1|9": 1, "2|8": 1 };

  function comboKind(a, b) {
    const k = Math.min(a, b) + "|" + Math.max(a, b);
    if (COMBO_BAD[k]) return "凶";
    if (COMBO_GOOD[k]) return "吉";
    if (a === 5 || b === 5) return "凶";
    return "平";
  }

  const LV_ORDER2 = ["催旺", "无碍", "暂解", "反制", "中平", "耗", "受制", "加重"];
  function worseLv(a, b) {
    const ia = LV_ORDER2.indexOf(a) < 0 ? 4 : LV_ORDER2.indexOf(a);
    const ib = LV_ORDER2.indexOf(b) < 0 ? 4 : LV_ORDER2.indexOf(b);
    return ia >= ib ? a : b;
  }
  function roomLevel(sc) {
    /* 阈值经九运 24 山实跑校准：九运只九紫当令、一白生气，其余七宫本就退死，
       若按高分区间划级，一张盘会出现七处「忌」，对选房没有指导意义。 */
    if (sc >= 75) return "优";
    if (sc >= 60) return "良";
    if (sc >= 45) return "可";
    if (sc >= 32) return "慎";
    return "忌";
  }

  function rateRooms(pan, year, curYun) {
    const cur = curYun || pan.curYun || pan.yun;
    const s = shenSha(year);
    const c = pan.cells;
    const rows = [];
    let wuHuang = 5;
    for (let g = 1; g <= 9; g++) if (s.yearPan[g] === 5) wuHuang = g;
    for (let g = 1; g <= 9; g++) {
      const cell = c[g];
      const ysG = s.yearPan[g];
      const wsS = wangShuai(cell.shan, cur)[0];
      const wsX = wangShuai(cell.xiang, cur)[0];
      rows.push({ g: g, gong: cell.gong, dir: cell.dir,
                  shan: cell.shan, xiang: cell.xiang, yun: cell.yun,
                  wsS: wsS, wsX: wsX, combo: comboKind(cell.shan, cell.xiang),
                  yearLv: worseLv(liunianJudge(cell.shan, ysG, cur)[2],
                                  liunianJudge(cell.xiang, ysG, cur)[2]),
                  wuHuang: g === wuHuang, rooms: {} });
    }
    ROOMS.forEach(function (rd) {
      const name = rd[0], a = rd[1], b = rd[2], k = rd[3], w5 = rd[4], invert = rd[5];
      rows.forEach(function (r) {
        let sc = 46 + a * WS_SCORE[r.wsS] + b * WS_SCORE[r.wsX];
        sc += k * COMBO_SCORE[r.combo] * (invert ? -0.4 : 1);
        sc += 0.5 * (YEAR_SCORE[r.yearLv] || 0);
        if (r.shan === r.xiang) {
          if (r.wsS === "旺" || r.wsS === "生") sc += 8;
          else if (r.wsS === "死" || r.wsS === "煞") sc -= 8;
        }
        if (r.wuHuang) sc -= 18 * w5;
        sc = Math.max(0, Math.min(100, sc));
        r.rooms[name] = { score: Math.round(sc * 10) / 10, level: roomLevel(sc) };
      });
    });
    return { rows: rows, wuHuang: wuHuang,
             note: "评分为本技能自订，权重见 references/08，非古法" };
  }

  /* ---------------------------------------------------------- 汇总 */
  /** 逐宫完整分析 */
  function analyze(pan, year) {
    const s = shenSha(year);
    const cy = pan.curYun;
    const rows = [];
    for (let g = 1; g <= 9; g++) {
      const c = pan.cells[g];
      const ysG = s.yearPan[g];
      const adv = colorAdvice(c.shan, c.xiang, cy, ysG, true);
      rows.push({
        g: g, gong: c.gong, dir: c.dir, yun: c.yun,
        shan: c.shan, xiang: c.xiang, ys: ysG,
        wsS: wangShuai(c.shan, cy)[0], wsX: wangShuai(c.xiang, cy)[0],
        isWuHuang: g === s.wuHuangGong,
        adv: adv,
        jdS: liunianJudge(c.shan, ysG, cy)[2],
        jdX: liunianJudge(c.xiang, ysG, cy)[2],
      });
    }
    const pick = lv => rows.filter(r => r.jdS === lv || r.jdX === lv).map(r => r.gong);
    return { shen: s, rows: rows,
             good: pick("催旺"), bad: pick("加重"), help: pick("暂解") };
  }

  return { SHAN, SHAN_CENTER, GUA_OF_SHAN, YUAN_LONG, GONG_NAME, GONG_SHAN,
           GONG_DIR, FLY_PATH, GRID, STAR_NAME, STAR_WX, STAR_COLOR, TIGUA,
           YUN_START, SAN_YUAN, ZHI_LIST, mod9, fly, yangOf, sameYuanShan,
           opposite, shanByDegree, jianQual, yunOfYear, yearRange, yearStar, yearGZ,
           monthStar, wangShuai, judgePattern, buildPan, shenSha, shengKe,
           liunianJudge, comboOf, colorAdvice, analyze, COLOR_SET, TABOO,
           SHENG_WX, KE_WX, LV_ACT,
           /* 扩充判定（与 xuankong.py 同构） */
           TI_THR, TI_MODES, tiResolve, diYun, ruQiu, heShi, chengMen, fuYin,
           sanBanFacts, daJieFacts, judgeExtra, rateRooms, roomLevel, comboKind,
           ROOMS, WS_SCORE, COMBO_SCORE, YEAR_SCORE, GONG_NEIGHBOR };
}));
