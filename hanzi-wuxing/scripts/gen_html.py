# -*- coding: utf-8 -*-
"""生成单页查询界面（数据内嵌，双击即用，无需服务器）"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TSV = os.path.join(ROOT, "assets", "data", "常用汉字五行属性查询.tsv")
OUT = os.path.join(ROOT, "assets", "常用汉字五行属性查询.html")

# ---------------------------------------------------------------- 可选扩展插槽
# 发行版不携带 extra_opt.py（该文件属本地可选件，打包时已剔除），因此下面的
# import 必然失败，走空实现 → 页面不注入任何额外 CSS／HTML／JS，行为与体积
# 同「没有这个插槽」。本地若放回 extra_opt.py，插槽才会生效。
try:
    from extra_opt import build_extra
except Exception:
    def build_extra(verbose=True):
        if verbose:
            print("  · 扩展插槽为空（无 extra_opt），不渲染。")
        return "", ""





TPL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>常用汉字五行属性查询</title>
<style>
:root{
  --mu:#2f8f5b; --huo:#c0392b; --tu:#a8761c; --jin:#7d7256; --shui:#1f5f8b;
  --bg:#faf8f3; --card:#fffdf9; --line:#e3ded1; --ink:#2b2a26; --dim:#85806f;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:"PingFang SC","Microsoft YaHei","Hiragino Sans GB",sans-serif;
  font-size:14px;line-height:1.6}
.wrap{max-width:1120px;margin:0 auto;padding:28px 20px 60px}
h1{font-family:"Songti SC","SimSun",serif;font-size:30px;margin:0 0 6px;letter-spacing:.06em}
.sub{color:var(--dim);font-size:13px;margin-bottom:22px}
.sub b{color:var(--ink);font-weight:600}
.rule{background:var(--card);border:1px solid var(--line);border-radius:6px;
  padding:12px 16px;margin-bottom:20px;font-size:13px;color:#54514a}
.rule code{background:#f0ece1;padding:1px 5px;border-radius:3px;font-size:12px}
/* 规则块改成可折叠（details），手机端默认收起，首屏直接看到输入框 */
details.rule>summary{cursor:pointer;font-weight:600;color:#54514a;list-style:none;user-select:none;outline:none}
details.rule>summary::-webkit-details-marker{display:none}
details.rule>summary::before{content:"▸ ";color:#a39a80}
details.rule[open]>summary::before{content:"▾ "}
details.rule[open]>summary{margin-bottom:8px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:8px;
  padding:16px 18px;margin-bottom:18px}
.row{display:flex;gap:14px;align-items:center;flex-wrap:wrap}
label.lb{font-size:12px;color:var(--dim);min-width:34px}
input[type=text]{flex:1;min-width:220px;padding:9px 12px;border:1px solid var(--line);
  border-radius:5px;font-size:15px;background:#fff;color:var(--ink);outline:none;
  font-family:inherit}
input[type=text]:focus{border-color:#b9b09a}
select{padding:8px 10px;border:1px solid var(--line);border-radius:5px;
  background:#fff;color:var(--ink);font-size:13px;font-family:inherit}
.wxbtn{padding:6px 15px;border:1px solid var(--line);border-radius:20px;background:#fff;
  cursor:pointer;font-size:13px;color:var(--ink);transition:.15s;font-family:inherit}
.wxbtn:hover{border-color:#c9c2ae}
.wxbtn.on{color:#fff;border-color:transparent}
.wxbtn.on[data-w="木"]{background:var(--mu)}
.wxbtn.on[data-w="火"]{background:var(--huo)}
.wxbtn.on[data-w="土"]{background:var(--tu)}
.wxbtn.on[data-w="金"]{background:var(--jin)}
.wxbtn.on[data-w="水"]{background:var(--shui)}
/* 「全部」原本是 data-w=""，上面五条都没有它，选中态看不出高亮 → 补一条 */
.wxbtn.on[data-w=""]{background:#6b6555}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:18px 20px;
  margin-bottom:16px}
.big{display:flex;gap:26px;align-items:flex-start;flex-wrap:wrap}
.glyph{font-family:"Songti SC","SimSun",serif;font-size:82px;line-height:1;
  padding:4px 14px 10px;border-radius:6px;background:#f3efe4;min-width:112px;text-align:center}
.meta{flex:1;min-width:280px}
.meta .py{color:var(--dim);font-size:15px;margin-bottom:10px;letter-spacing:.04em}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:8px 18px;
  margin-bottom:12px}
.kv div{font-size:13px}
.kv span{color:var(--dim);display:inline-block;min-width:56px}
.badge{display:inline-block;padding:2px 11px;border-radius:20px;color:#fff;font-size:13px}
.note{font-size:13px;color:#54514a;background:#f6f2e7;border-left:3px solid #d8cfb6;
  padding:8px 12px;border-radius:0 4px 4px 0}
table{width:100%;border-collapse:collapse;font-size:13px}
th{text-align:left;color:var(--dim);font-weight:500;font-size:12px;
  border-bottom:1px solid var(--line);padding:7px 8px;position:sticky;top:0;background:var(--card)}
td{padding:6px 8px;border-bottom:1px solid #f2eee3;vertical-align:top}
tr.g{cursor:pointer}
tr.g:hover td{background:#f7f3e8}
td.gly{font-family:"Songti SC","SimSun",serif;font-size:19px}
td.c{text-align:center;color:#54514a}
.mk{font-size:11px;padding:1px 6px;border-radius:3px;background:#eee9db;color:#6a6455}
.mk.音{background:#f3e6e0;color:#a4553f}
.mk.义{background:#e6efe2;color:#5a7a4a}
.mk.义存疑{background:#f5ecd8;color:#8a6d2f}
.mk.义本包{background:#eaf1e6;color:#4d6b3f;border:1px dashed #b9c9ae}
.mk.数{background:#e8ecf6;color:#3f527a}
.mk.支{background:#e5e9f2;color:#4a5c85}
.mk.虫{background:#e8e2f0;color:#5f4f7a}
.jian{font-size:12px;color:#8a8474}
.sum{color:var(--dim);font-size:13px;margin:10px 0 4px}
.sum b{color:var(--ink)}
.scroll{max-height:620px;overflow:auto}
.hint{color:var(--dim);font-size:12px;margin-top:10px;line-height:1.8}
.hidden{display:none}
.bar{display:flex;gap:2px;height:6px;border-radius:3px;overflow:hidden;margin:8px 0 14px}
.bar i{display:block;height:100%}

/* ===== 两种用法分区（2026-11-05 增） =====
   本页其实是两个互不影响的入口：① 输入框查单字 → 出详情卡；② 五行／笔画下拉筛表。
   原先两块是同款白卡、都没有标题，用户会把 ② 当成 ① 的附加条件。 */
.sect{display:flex;align-items:center;gap:7px;margin:0 0 9px}
.sect .no{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;
  width:19px;height:19px;border-radius:50%;background:#54514a;color:#fff;
  font-size:12px;font-weight:600;line-height:1}
.sect .t{font-size:15px;font-weight:600;letter-spacing:.02em}
.usetip{font-size:12.5px;color:#6f6a5c;line-height:1.75;margin:0 0 12px;
  padding-left:9px;border-left:2px solid #ded7c4}
.usetip b{color:#4a4536;font-weight:600}

/* ===== 移动端适配（2026-10-27 增） =====
   目标：375–430px 竖屏可读可点，不横向溢出。
   要点：① input 字号必须 16px，否则 iOS Safari 聚焦时自动放大页面；
        ② 触控目标 ≥40px 高；③ 手机隐藏「简画／繁画／兼行」三列，
           相应 colspan 由 JS 按同一媒体查询同步（见 NCOL）；
        ④ meta 的 min-width 在桌面是 280px，手机上必须放开，否则撑破。 */
@media (max-width:680px){
  body{font-size:15px;-webkit-text-size-adjust:100%}
  .wrap{max-width:100%;padding:16px 12px calc(40px + env(safe-area-inset-bottom))}
  h1{font-size:22px;letter-spacing:.04em}
  .sub{font-size:12px;margin-bottom:14px;line-height:1.7}
  .rule{font-size:12px;line-height:1.75;padding:10px 12px;margin-bottom:14px}
  .rule code{font-size:11px}
  .panel{padding:12px;margin-bottom:12px;border-radius:6px}
  .sect{margin-bottom:8px}
  .sect .t{font-size:14.5px}
  .usetip{font-size:12px;line-height:1.7;margin-bottom:10px}
  .row{gap:8px}
  label.lb{min-width:30px;font-size:11px}
  input[type=text]{flex:1 1 100%;min-width:0;width:100%;font-size:16px;padding:11px 12px}
  select{font-size:16px;padding:10px;width:100%;max-width:100%}
  .wxbtn{padding:9px 15px;font-size:14px;min-height:40px;min-width:52px}
  .card{padding:14px;margin-bottom:12px}
  .big{gap:12px}
  .glyph{font-size:54px;min-width:78px;padding:6px 10px 8px}
  .meta{flex:1 1 100%;min-width:0}
  .meta .py{font-size:14px;margin-bottom:8px}
  .kv{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px 12px}
  .kv div{font-size:12px}
  .kv span{min-width:48px}
  .note{font-size:12px;padding:8px 10px}
  .scroll{max-height:66vh;overflow:auto;-webkit-overflow-scrolling:touch}
  /* 手机表格：固定布局＋只留 6 个核心列（字/康熙/读音/五行/判定/注）。
     隐藏的是 2 繁体、3 简画、4 繁画、6 部首、9 兼行——这五项详情卡片里都有。
     这样表格不用横向滚动，注列也有空间。 */
  table{font-size:12px;table-layout:fixed;width:100%}
  thead th{width:auto!important;white-space:normal}
  th:nth-child(1){width:34px!important}
  th:nth-child(5){width:40px!important}
  th:nth-child(7){width:58px!important}
  th:nth-child(8){width:46px!important}
  th:nth-child(10){width:48px!important}
  th:nth-child(2),td:nth-child(2),
  th:nth-child(3),td:nth-child(3),
  th:nth-child(4),td:nth-child(4),
  th:nth-child(6),td:nth-child(6),
  th:nth-child(9),td:nth-child(9){display:none}
  /* 注列手机上最多 3 行，超出点行看详情 */
  .note-cell{display:block;max-height:3.6em;overflow:hidden}
  th{font-size:11px;padding:6px 4px}
  td{padding:5px 4px}
  td.gly{font-size:17px}
  .sum{font-size:12px}
  .hint{font-size:11px;line-height:1.75}
}
/* 超窄屏（≤360px）进一步收紧 */
@media (max-width:360px){
  .glyph{font-size:44px;min-width:64px}
  .wxbtn{padding:8px 12px;min-width:46px}
  th{font-size:10px}
}
__EXTRA_CSS__
</style>
</head>
<body>
<div class="wrap">
  <h1>常用汉字五行属性查询</h1>
  <div class="sub">常用字 <b id="total">—</b> 字　·　判定顺序 <b>数 → 干/支/肖/液 → 虫类 → 形 → 义 → 音</b>　·　数据源 Unihan（Unicode 官方）</div>

  <details class="rule" id="rulebox" open>
    <summary>判定规则说明（五条判据，点开看细则）</summary>
    规则零之一 <code>数</code> 数字字按<b>河图数</b>判（《尚书大传·五行传》：天一生水…地十成之），
    共 11 字＝一–十 加补条「两」（两即二之异名，同判火）；取字义所指的数目，<b>不取笔画</b>。
    超域数词（百千万亿零）与分数、模糊量词仍拒判。<br>
    规则零 <code>支</code><code>干</code><code>肖</code> 三十四个干支生肖字按符号属性判，优先于形法；
    <code>液</code> 是酉部液体例外（酒、醋、酸、醇等 8 字判水，其余酉部字随部判金）；
    <code>虫</code> 是虫部<b>分类部</b>——部内分飞虫火、爬虫土、介壳金三类，逐字判，部行已取消；
    规则一 <code>形</code> 看部首指向的物象（<b>取用部双轨</b>：康熙部首＝形符，优先；康熙部无物象时按简体字形自
己的现代部首补位，标<b>现代补位</b>——钦 康熙归欠部无物象，简体归钅部故判金）；规则二 <code>义</code> 部首无物象时看字义指向的物象；
    规则三 <code>音</code> 形义皆无解时，按韵腹舌位取（<b>新法，非古法</b>，仅作兜底）。
    音法值一律标<b>低可靠度·仅供参考</b>：韵腹只有六类，同韵腹必同判，不是逐字判定。<br>
    <code>义·转判</code> 是 2026-10-26 从「拒判」里解出的 62 字：可按配属表明文（五体／五色）
    或本包既有先例逐字判，注栏写明依据与档位。歹部、鬼部仍拒判（所指为事、非实物）；
    其余原拒判字改标<b>无字义依据·音法代理</b>——值可用，但由韵腹推出，属最低一档。<br>
    <b>兼行</b>是双属：两条独立判据（形旁层 / 符号层 / 配属层）结论不同时并列记载，
    灰色小字为兼行，统计与取用一律只算主行。康熙笔画按部首还原计画（氵算 4、艹算 6）。
  </details>

  <div class="panel">
    <div class="sect"><span class="no">1</span><span class="t">查单个字</span></div>
    <div class="row">
      <input type="text" id="q" placeholder="输入一个汉字，如：清" autofocus aria-label="输入一个汉字">
    </div>
    <div class="usetip">这里只看<b>一个字</b>的五行与判定依据。要按笔画、五行成批挑字，用下面第 <b>2</b> 种——两个入口互不影响。</div>
  </div>

  <div id="detail"></div>

  <div class="panel">
    <div class="sect"><span class="no">2</span><span class="t">按笔画 · 五行挑字</span></div>
    <div class="usetip">起名挑字用。五行、简体笔画、康熙笔画、判定来源<b>同时生效</b>（取交集），选得越多范围越小；
      起名按<b>康熙笔画</b>看。结果在下方表格，点任意一行看该字详情。</div>
    <div class="row" style="margin-bottom:12px">
      <label class="lb">五行</label>
      <button class="wxbtn on" data-w="">全部</button>
      <button class="wxbtn" data-w="木">木</button>
      <button class="wxbtn" data-w="火">火</button>
      <button class="wxbtn" data-w="土">土</button>
      <button class="wxbtn" data-w="金">金</button>
      <button class="wxbtn" data-w="水">水</button>
    </div>
    <div class="row">
      <label class="lb">笔画</label>
      <select id="bs"><option value="">简体笔画 · 不限</option></select>
      <select id="ks"><option value="">康熙笔画 · 不限</option></select>
      <select id="rl">
        <option value="">判定来源 · 不限</option>
        <option value="数">数字（河图数·规则零之一）</option>
        <option value="支">地支（规则零）</option>
        <option value="干">天干（规则零）</option>
        <option value="肖">生肖（规则零）</option>
        <option value="液">酉部液体例外</option>
        <option value="虫">虫部分类（飞/爬/介）</option>
        <option value="形">形法</option>
        <option value="义">义法</option>
        <option value="义·存疑">义法（存疑）</option>
        <option value="义·本包">义法·本包判据</option>
        <option value="义·转判">义法·拒判转判</option>
        <option value="音">音法（含音法代理）</option>
        <option value="音·拒判">音法·拒判（值不采用）</option>
      </select>
    </div>
  </div>

  <div class="sum" id="sum"></div>
  <div class="bar" id="bar"></div>
  <div class="panel scroll">
    <table>
      <thead><tr>
        <th style="width:46px">字</th><th style="width:46px">繁体</th>
        <th style="width:52px">简画</th><th style="width:52px">繁画</th>
        <th style="width:56px">康熙</th><th style="width:52px">部首</th>
        <th style="width:88px">读音</th><th style="width:52px">五行</th>
        <th style="width:44px">兼行</th><th style="width:52px">判定</th><th>注</th>
      </tr></thead>
      <tbody id="tb"></tbody>
    </table>
  </div>
  <div class="hint">
    点击任意一行可查看该字详情。本页只收 GB2312 的 <b>6763 个常用字</b>，
    字典外的生僻字与 GBK 扩展字（玥、頔、頡）不给值、不做猜测；繁体字若其简体在库内会自动按简体判。<br>
    五行分布不均（木、土偏多，火、金偏少）是物象结构决定的，不是算法偏差——
    植物类部首天然多，火类部首只有 9 个。取用时应知道这个限制。<br>
    虫部为分类部，飞虫火、爬虫土、介壳金、非虫按义，共 46 字逐字判；
    字典外的虫部字（蚯、蚓、蟑、螂）本页不给值，请按同一判据人工判。
  </div>
</div>

<script>
const RAW = "__DATA__";
const COLS = ["简体","简体笔画","繁体","繁体笔画","康熙笔画","部首","部首号","康熙部首","康熙部首号","归部来源","读音","五行","兼行","判定","注","级别"];
const ROWS = RAW.trim().split("\n").map(l=>{
  const a = l.split("\t"); const o = {};
  COLS.forEach((c,i)=>o[c]=a[i]===undefined?"":a[i]);
  return o;
});
const WX = {"木":"var(--mu)","火":"var(--huo)","土":"var(--tu)","金":"var(--jin)","水":"var(--shui)"};
const IDX = {}; ROWS.forEach(r=>{IDX[r["简体"]]=r; if(r["繁体"]&&r["繁体"]!==r["简体"])IDX[r["繁体"]]=r;});
document.getElementById("total").textContent = ROWS.length;

// 填充笔画下拉
function fillSel(el, key){
  const s = new Set(ROWS.map(r=>parseInt(r[key])).filter(x=>!isNaN(x)));
  [...s].sort((a,b)=>a-b).forEach(v=>{
    const o=document.createElement("option"); o.value=v; o.textContent=v+" 画"; el.appendChild(o);
  });
}
fillSel(document.getElementById("bs"),"简体笔画");
fillSel(document.getElementById("ks"),"康熙笔画");

let fw="", fb="", fk="", fr="";

function badge(w){return `<span class="badge" style="background:${WX[w]||'#888'}">${w||'—'}</span>`;}
function mkCls(t){return t==="数"?"数":(t==="音"||t==="音·拒判")?"音":t==="义"?"义":t==="义·存疑"?"义存疑":t==="义·本包"?"义本包":t==="支"?"支":t==="虫"?"虫":"";}

function detail(r){
  const el = document.getElementById("detail");
  if(!r){el.innerHTML="";return;}
  const same = r["繁体"]===r["简体"];
  el.innerHTML = `<div class="card"><div class="big">
    <div class="glyph">${r["简体"]}</div>
    <div class="meta">
      <div class="py">${r["读音"]||"—"}</div>
      <div class="kv">
        <div><span>简体</span>${r["简体"]} · ${r["简体笔画"]} 画</div>
        <div><span>繁体</span>${same?"（同形）":r["繁体"]+" · "+r["繁体笔画"]+" 画"}</div>
        <div><span>康熙笔画</span>${r["康熙笔画"]} 画</div>
        <div><span>部首</span>${r["部首"]}（第${r["部首号"]}部）${r["归部来源"]==="现代补位"?'　<span class="jian">现代补位</span>':""}</div>
        ${r["康熙部首"]&&r["康熙部首"]!==r["部首"]?`<div><span>康熙部首</span>${r["康熙部首"]}（无物象，形法不可判，改按简体字形取部）</div>`:""}
        <div><span>五行</span>${badge(r["五行"])}${r["兼行"]?`　兼行 <span class="jian">${r["兼行"]}</span>`:""}</div>
        <div><span>判定</span>${r["判定"]}</div>
      </div>
      <div class="note">${r["注"]||"（无特别说明）"}</div>
    </div></div></div>`;
}

function render(){
  let sel = ROWS.filter(r=>
    (!fw || r["五行"]===fw) &&
    (!fb || r["简体笔画"]===fb) &&
    (!fk || r["康熙笔画"]===fk) &&
    (!fr || r["判定"]===fr));
  const cond=[];
  if(fw)cond.push("五行"+fw); if(fb)cond.push("简体"+fb+"画");
  if(fk)cond.push("康熙"+fk+"画"); if(fr)cond.push("判定"+fr);
  document.getElementById("sum").innerHTML =
    `条件：<b>${cond.join("，")||"全部"}</b>　匹配 <b>${sel.length}</b> 字`;

  // 分布条
  const dist={}; ROWS.filter(r=>(!fb||r["简体笔画"]===fb)&&(!fk||r["康熙笔画"]===fk)&&(!fr||r["判定"]===fr))
    .forEach(r=>dist[r["五行"]]=(dist[r["五行"]]||0)+1);
  const tot=Object.values(dist).reduce((a,b)=>a+b,0)||1;
  document.getElementById("bar").innerHTML =
    ["木","火","土","金","水"].map(w=>dist[w]?`<i style="background:${WX[w]};width:${dist[w]/tot*100}%" title="${w} ${dist[w]}"></i>`:"").join("");

  const tb=document.getElementById("tb");
  // 手机端一次渲染 120 行足够（屏幕小、DOM 越少越顺），桌面保持 400
  const LIM=window.matchMedia('(max-width:680px)').matches?120:400;
  tb.innerHTML = sel.slice(0,LIM).map((r,i)=>`<tr class="g" data-i="${ROWS.indexOf(r)}">
    <td class="gly">${r["简体"]}</td><td class="gly" style="color:#8a8474">${r["繁体"]===r["简体"]?"":r["繁体"]}</td>
    <td class="c">${r["简体笔画"]}</td><td class="c">${r["繁体笔画"]}</td>
    <td class="c">${r["康熙笔画"]}</td><td class="c">${r["部首"]}</td>
    <td class="c">${r["读音"]}</td><td class="c">${badge(r["五行"])}</td>
    <td class="c"><span class="jian">${r["兼行"]||""}</span></td>
    <td class="c"><span class="mk ${mkCls(r["判定"])}">${r["判定"]}</span></td>
    <td><span class="note-cell" style="color:#6a6455">${r["注"]}</span></td></tr>`).join("");
  if(sel.length>LIM) tb.innerHTML += `<tr><td colspan="${window.matchMedia('(max-width:680px)').matches?6:11}" style="color:#85806f;padding:10px 8px">仅显示前 ${LIM} 行（共 ${sel.length} 字），请加筛选条件缩小范围。</td></tr>`;
}

document.getElementById("q").addEventListener("input",e=>{
  const v=e.target.value.replace(/\s+/g,"");
  if(!v){detail(null);return;}
  detail(IDX[v[0]]||{简体:v[0],"简体笔画":"—","繁体":"—","繁体笔画":"—","康熙笔画":"—","部首":"—","部首号":"—","读音":"—","五行":"—","判定":"字典外","注":"本页只收 GB2312 的 6763 个常用字，此字不在其中。繁体字若其简体在库内（如 龍→龙）会自动按简体判定；其余生僻字与 GBK 扩展字（玥、頔、頡）本页不给值，不做猜测。"});
});

document.querySelectorAll(".wxbtn").forEach(b=>b.addEventListener("click",()=>{
  document.querySelectorAll(".wxbtn").forEach(x=>x.classList.remove("on"));
  b.classList.add("on"); fw=b.dataset.w; render();
}));
document.getElementById("bs").addEventListener("change",e=>{fb=e.target.value;render();});
document.getElementById("ks").addEventListener("change",e=>{fk=e.target.value;render();});
document.getElementById("rl").addEventListener("change",e=>{fr=e.target.value;render();});
document.getElementById("tb").addEventListener("click",e=>{
  const tr=e.target.closest("tr.g"); if(!tr)return;
  detail(ROWS[+tr.dataset.i]);
  window.scrollTo({top:0,behavior:"smooth"});
});

// 手机端默认收起规则说明，让输入框落在首屏；桌面端保持展开。
// 同时监听宽度变化：转屏或改窗宽后重新同步，但用户手动展开后不强制重置。
(function(){
  var rb=document.getElementById('rulebox');
  if(!rb||!window.matchMedia) return;
  var mq=window.matchMedia('(max-width:680px)');
  function sync(first){ if(mq.matches) rb.open=false; else if(first) rb.open=true; }
  sync(true);
  var h=function(){ sync(false); };
  if(mq.addEventListener) mq.addEventListener('change',h); else if(mq.addListener) mq.addListener(h);
})();

render();
</script>
__EXTRA_HTML__
</body>
</html>
"""


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    with open(TSV, encoding="utf-8") as f:
        lines = f.read().strip().split("\n")
    header = lines[0].split("\t")
    assert header[:11] == ["简体", "简体笔画", "繁体", "繁体笔画", "康熙笔画",
                           "部首", "部首号", "康熙部首", "康熙部首号", "归部来源", "读音"], header
    # 全列写入：早先截到 [:11] 把「注」丢掉，详情卡里的判定理由一直是空字符串
    data = "\n".join(lines[1:])
    assert "__DATA__" in TPL
    # JS 字符串字面量不能跨行：把换行转成 \n 转义（数据本身不含反斜杠，已校验）
    assert "\\" not in data and '"' not in data, "数据含需转义字符"
    html = TPL.replace("__DATA__", data.replace("\n", "\\n"))
    dcss, dhtml = build_extra()
    html = html.replace("__EXTRA_CSS__", dcss).replace("__EXTRA_HTML__", dhtml)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    kb = os.path.getsize(OUT) / 1024
    print(f"写出 {OUT}  ({kb:.0f} KB，{len(lines)-1} 字)")


if __name__ == "__main__":
    main()
