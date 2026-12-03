/* 开盘器前端冒烟机检：用最小 DOM 替身跑一遍 app.js 的启动链。
 *
 * 为什么需要它：`verify_js.py` 只验引擎算得对不对，验不了「页面打开是白板」——
 * 那类错误（拼字符串出错、getElementById 拿到 null、模板 id 改名忘了同步）
 * 在浏览器里只表现为一块区域空着，肉眼也要点开才看得出。
 * 这个脚本跑 `启动 → recompute → renderAll`，断言四组替卦口径都不抛异常，
 * 且右栏确实生成了新增的「格局细目」「房间评分」两块。
 *
 * 用法：node check_app.js      退出码 0 表示通过
 *
 * 注意：这是**结构检查**，不判断样式与排版。排版仍要在浏览器里看。
 */
const fs = require("fs");
const path = require("path");

const DIR = __dirname;
const CASES = [
  // [说明, INIT, 期望的说明栏标签, 该组是否为四格局（决定有无「外局」核验行）]
  ["默认·宽派·正向", { duXiang: 180, buildYun: 9, tiMode: "loose" }, "下卦正向", true],
  ["严派·偏 3.5°", { duXiang: 183.5, buildYun: 9, tiMode: "strict" }, "兼向"],
  ["强制下卦·偏 7°", { duXiang: 187, buildYun: 9, tiMode: "xiagua" }, "强制下卦", true],
  ["强制替卦·五运", { duXiang: 179, buildYun: 5, tiMode: "tigua" }, "强制替卦", true],
  ["磁偏折算·西偏 6°", { duXiang: 183.5, decl: -6, buildYun: 9, tiMode: "loose" }, "下卦正向", true],
  ["手机测向·宽派正向", { duXiang: 183.5, buildYun: 9, tiMode: "loose", measure: "phone" }, "下卦正向", true],
];

function mkStyle() {
  return new Proxy({}, {
    get: (t, k) => {
      if (k === "setProperty" || k === "removeProperty") return () => {};
      if (k === "getPropertyValue") return () => "";
      return t[k] === undefined ? "" : t[k];
    },
    set: (t, k, v) => { t[k] = v; return true; },
  });
}

function mkEl(id) {
  return {
    id, innerHTML: "", textContent: "", value: "", checked: true,
    style: mkStyle(), dataset: {}, files: null,
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    getBoundingClientRect: () => ({ width: 900, height: 640, left: 0, top: 0,
                                   right: 900, bottom: 640, x: 0, y: 0 }),
    _h: {},
    addEventListener(t, f) { (this._h[t] = this._h[t] || []).push(f); },
    removeEventListener() {}, appendChild() {},
    setAttribute() {}, getAttribute() { return null; }, removeAttribute() {},
    closest() { return null; }, contains() { return false; }, focus() {},
    setPointerCapture() {}, releasePointerCapture() {},
    querySelector() { return mkEl("q"); }, querySelectorAll() { return []; },
    click() {}, getContext() { return null; },
    children: [],
    parentNode: { clientWidth: 900, clientHeight: 640, scrollWidth: 900, style: {} },
    naturalWidth: 800, naturalHeight: 600,
    clientWidth: 900, clientHeight: 640, scrollWidth: 900, scrollHeight: 640,
    offsetWidth: 900, offsetHeight: 640,
  };
}

function run(init, after) {
  const store = {};
  const doc = {
    getElementById(id) { return store[id] || (store[id] = mkEl(id)); },
    createElement(t) { return mkEl("new_" + t); },
    addEventListener() {},
    querySelector() { return mkEl("q"); },
    querySelectorAll() { return []; },
    body: mkEl("body"), documentElement: mkEl("html"),
  };
  const win = {
    __INIT__: init,
    innerWidth: 1440, innerHeight: 900,
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener() {}, print() {}, location: { search: "" },
    requestAnimationFrame: f => f(),
  };
  const g = global;
  const saved = { document: g.document, window: g.window, XK: g.XK };
  g.document = doc;
  g.window = win;
  g.location = win.location;
  g.matchMedia = win.matchMedia;
  g.ResizeObserver = class { observe() {} disconnect() {} unobserve() {} };
  g.Image = function () { return mkEl("img"); };
  g.FileReader = class { readAsDataURL() {} };
  g.URL = { createObjectURL: () => "blob:x", revokeObjectURL() {} };
  g.requestAnimationFrame = f => f();
  g.self = win;
  g.navigator = { userAgent: "node" };

  try {
    // 引擎的 UMD：无 module 时挂到 self.XK，与浏览器里的全局同名
    new Function("self", "module", fs.readFileSync(path.join(DIR, "xk_engine.js"), "utf8"))(win, undefined);
    if (!win.XK) throw new Error("引擎未挂到 self.XK");
    g.XK = win.XK;
    new Function(fs.readFileSync(path.join(DIR, "app.js"), "utf8"))();
    const snapCards = store["cards"] ? store["cards"].innerHTML : "";  // 回放前的快照
    if (after) after(store, win);   // 交互回放要在还原全局之前跑，否则闭包里的 XK 已失效
    return { cards: snapCards,
             tag: store["anaTag"] ? store["anaTag"].textContent : "",
             hTi: store["hTi"] ? store["hTi"].innerHTML : "",
             ana: store["anaBd"] ? store["anaBd"].innerHTML : "",
             els: store };
  } finally {
    Object.assign(g, saved);
  }
}

let bad = 0;
CASES.forEach(([label, init, wantTag, wantExt]) => {
  const errs = [];
  let r, dragZuo = null;
  try {
    r = run(init, store => {
      if (init.decl == null) return;
      const fns = (store["duXiang"] && store["duXiang"]._h.input) || [];
      fns.forEach(f => f({ target: { value: "190" } }));
      dragZuo = (store["bZuo"] || {}).innerHTML || "";
    });
  } catch (e) {
    console.log(`✗ ${label}　启动抛异常：${e.message}`);
    bad++;
    return;
  }
  if (!r.cards || r.cards.length < 3000) errs.push(`右栏几乎为空（${r.cards.length} 字）`);
  // 四格局必须提醒核外局（格在盘上、局在门外）；平局不判格局，也就不该出现这一行
  const hasExt = r.cards.indexOf("外局") >= 0;
  if (wantExt && !hasExt) errs.push("四格局缺外局核验");
  if (!wantExt && hasExt) errs.push("平局却出现外局核验");
  ["格局细目", "房间评分", "地运", "城门", "伏反吟", "打劫"].forEach(k => {
    if (r.cards.indexOf(k) < 0) errs.push("缺「" + k + "」");
  });
  if (init.decl != null) {
    if (r.cards.indexOf("磁偏") < 0) errs.push("缺「磁偏」记录");
    if (r.cards.indexOf("183.5") < 0) errs.push("磁偏记录未写磁读");
    if (r.cards.indexOf("177.5") < 0) errs.push("磁偏记录未写折算后的真北");
    // 回放一次度数输入：磁读 190、δ −6 → 真北 184，仍在午山（若不折算会落到丁山）
    const zuoNow = (dragZuo || "").replace(/<[^>]+>/g, "");
    if (!dragZuo) errs.push("度数框未绑定 input，或回放未执行");
    else if (zuoNow.indexOf("午") < 0) errs.push("改了度数之后磁偏角失效：" + zuoNow.trim());
  }
  if (r.cards.indexOf("undefined") >= 0) errs.push("含 undefined");
  if (r.cards.indexOf("NaN") >= 0) errs.push("含 NaN");
  // 测量方式必须进说明栏：读报告的人要靠它判断这个度数敢不敢用
  const wantMea = { compass: "罗盘", phone: "手机", unknown: "未测" }[init.measure || "unknown"];
  if (!r.ana || r.ana.indexOf("测量方式") < 0) errs.push("说明栏缺「测量方式」");
  else if (r.ana.indexOf(wantMea) < 0) {
    errs.push("测量方式未按「" + (init.measure || "unknown") + "」渲染");
  }
  if (wantTag && r.tag.indexOf(wantTag) < 0) {
    errs.push("说明栏标签为「" + r.tag + "」，期望含「" + wantTag + "」");
  }
  if (!r.hTi || r.hTi.indexOf("4.5") < 0) errs.push("替卦提示未生成");

  if (errs.length) {
    console.log(`✗ ${label}　${errs.join("；")}`);
    bad++;
  } else {
    console.log(`✓ ${label}　${r.tag}`);
  }
});

/* ---------------------------------------------------------- 几何断言
   原冒烟只验「页面开了、块都在」，对叠图几何一断言都没有。
   这里直接调内部的 gongCell / cellGeom / gongOf / unrot / fitRectToImage，
   核九宫方位、图上为旋转、格线坐标与图片旋转换算。 */
function geomRun(init) {
  let hook = null;
  run(Object.assign({ __test: true }, init), (store, win) => {
    hook = win.__XK_GEOM__;
  });
  return hook;
}

const GEOM_CHECKS = [];
function geom(tag, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  GEOM_CHECKS.push({ tag, got, want, ok });
  if (!ok) bad++;
}
function near(tag, got, want, eps) {
  const ok = Math.abs(got - want) <= (eps || 1e-6);
  GEOM_CHECKS.push({ tag, got, want, ok });
  if (!ok) bad++;
}

{
  const g = geomRun({ duXiang: 180, buildYun: 9, upDir: 0 });
  if (!g) { console.log("✗ 几何钩子未挂出"); bad++; }
  else {
    // 无图时 renderGrid 会算一个近方形的 viewRect 用满舞台；这组直接测
    // 「用户给的 rect」到格线的换算，先把它清掉，免得断言打在自动版式上。
    g.state.viewRect = null;
    // 上＝北：坎在上、离在下、震在右、兑在左，中宫永远居中
    geom("上北·坎宫", g.gongCell(1), { col: 1, row: 0 });
    geom("上北·离宫", g.gongCell(9), { col: 1, row: 2 });
    geom("上北·震宫", g.gongCell(3), { col: 2, row: 1 });
    geom("上北·兑宫", g.gongCell(7), { col: 0, row: 1 });
    geom("上北·中宫", g.gongCell(5), { col: 1, row: 1 });
    geom("扇区·北", g.gongOf(0), 0);
    geom("扇区·东", g.gongOf(90), 2);
    geom("扇区·南", g.gongOf(180), 4);
    geom("扇区·西", g.gongOf(270), 6);

    g.setRect({ x: 0.2, y: 0.1, w: 0.6, h: 0.9 });
    const c = g.cellGeom(0, 0);
    near("格线·左上 x", c.x, 0.2);
    near("格线·左上 y", c.y, 0.1);
    near("格线·单格宽", c.w, 0.2);
    near("格线·单格高", c.h, 0.3);

    const u0 = g.unrot(3, 4, 0);
    near("旋转换算·0° x", u0[0], 3);
    near("旋转换算·0° y", u0[1], 4);
    const u90 = g.unrot(1, 0, 90);
    near("旋转换算·90° x", u90[0], 0, 1e-9);
    near("旋转换算·90° y", u90[1], -1, 1e-9);
    const u180 = g.unrot(2, 5, 180);
    near("旋转换算·180° x", u180[0], -2, 1e-9);
    near("旋转换算·180° y", u180[1], -5, 1e-9);

    const S = { width: 900, height: 600 };
    const fit = g.fitRectToImage(800, 600, S);
    geom("自动贴合·执行", fit, true);
    const r = g.activeRect();
    near("自动贴合·宽高比", (r.w * S.width) / (r.h * S.height), 800 / 600, 1e-6);
    near("自动贴合·居中 x", r.x, (1 - r.w) / 2);
    near("自动贴合·居中 y", r.y, (1 - r.h) / 2);
  }
}

{
  const g = geomRun({ duXiang: 180, buildYun: 9, upDir: 180 });
  if (!g) { console.log("✗ 几何钩子未挂出（上南）"); bad++; }
  else {
    geom("上南·坎宫翻到下", g.gongCell(1), { col: 1, row: 2 });
    geom("上南·离宫翻到上", g.gongCell(9), { col: 1, row: 0 });
    geom("上南·中宫仍居中", g.gongCell(5), { col: 1, row: 1 });
  }
}

{
  const g = geomRun({ duXiang: 180, buildYun: 9, upDir: 90 });
  if (!g) { console.log("✗ 几何钩子未挂出（上东）"); bad++; }
  else {
    geom("上东·震宫到上", g.gongCell(3), { col: 1, row: 0 });
    geom("上东·兑宫到下", g.gongCell(7), { col: 1, row: 2 });
  }
}

/* ---------------------------------------------------------- 星数落宫断言
   几何组只验「格子摆在哪」，不验「格子里是不是这一宫该有的星」。
   两类错误它抓不到：① 宫序错位（某宫的星画到别的宫）；
   ② 翻转 upDir 时把内容跟着位置一起转（内容本该跟宫位走，只让位置转）。
   这里直接从渲染出的 #grid 里抠每格的山星／向星／运星，与引擎给该宫的星逐宫比。 */
const STAR_CHECKS = [];
function star(tag, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  STAR_CHECKS.push({ tag, got, want, ok });
  if (!ok) bad++;
}

function starMap(store) {
  const el = store["grid"];
  const html = el ? el.innerHTML : "";
  // app.js 按 g=1..9 顺序拼串，所以第 g 段就是第 g 宫
  const parts = html.split('<div class="cell');
  const map = {};
  for (let g = 1; g <= 9; g++) {
    const blk = parts[g] || "";
    const s = blk.match(/class="num tagS"[^>]*>(\d)<\/div>/);
    const x = blk.match(/class="num tagX"[^>]*>(\d)<\/div>/);
    const y = blk.match(/class="yunN"[^>]*>运(\d)<\/div>/);
    map[g] = { shan: s ? +s[1] : null, xiang: x ? +x[1] : null, yun: y ? +y[1] : null };
  }
  return map;
}

function starCase(label, init) {
  let hook = null, map = null;
  try {
    run(Object.assign({ __test: true }, init), (store, win) => {
      hook = win.__XK_GEOM__; map = starMap(store);
    });
  } catch (e) {
    star(label + "·启动", "抛异常：" + e.message, "正常启动");
    return null;
  }
  if (!hook || !hook.state || !hook.state.pan) { star(label + "·钩子", "未挂出", "已挂出"); return null; }
  const cells = hook.state.pan.cells;
  for (let g = 1; g <= 9; g++) {
    const c = cells[g];
    // 中宫不标山向（设计如此），只标运星与「山X 向Y」的汇总
    star(label + "·" + g + "宫", map[g],
         { shan: g === 5 ? null : c.shan, xiang: g === 5 ? null : c.xiang, yun: c.yun });
  }
  return { hook, map };
}

const sDown = starCase("下卦", { duXiang: 180, buildYun: 9, tiMode: "loose", upDir: 0 });
starCase("替卦", { duXiang: 183.5, buildYun: 9, tiMode: "strict", upDir: 0 });
const sUp = starCase("上南翻转", { duXiang: 180, buildYun: 9, tiMode: "loose", upDir: 180 });
if (sDown && sUp) star("翻转只动位置不动星数", sUp.map, sDown.map);

if (GEOM_CHECKS.length) {
  const nOk = GEOM_CHECKS.filter(x => x.ok).length;
  console.log(`\n几何断言：通过 ${nOk}　失败 ${GEOM_CHECKS.length - nOk}`);
  GEOM_CHECKS.filter(x => !x.ok).forEach(x =>
    console.log(`  ✗ ${x.tag}　got=${JSON.stringify(x.got)} want=${JSON.stringify(x.want)}`));
}
if (STAR_CHECKS.length) {
  const nOk = STAR_CHECKS.filter(x => x.ok).length;
  console.log(`星数落宫：通过 ${nOk}　失败 ${STAR_CHECKS.length - nOk}`);
  STAR_CHECKS.filter(x => !x.ok).forEach(x =>
    console.log(`  ✗ ${x.tag}　got=${JSON.stringify(x.got)} want=${JSON.stringify(x.want)}`));
}
console.log(bad ? `\n失败 ${bad} 处`
                : `\n全部通过（${CASES.length} 组启动 + ${GEOM_CHECKS.length} 项几何 + ${STAR_CHECKS.length} 项落宫）`);
process.exit(bad ? 1 : 0);
