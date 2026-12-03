/* 开盘器交互层。依赖全局 XK（xk_engine.js） */
(function () {
  "use strict";

  const $ = id => document.getElementById(id);
  const stage = $("stage"), gridEl = $("grid"), rectEl = $("rect"), imgEl = $("plan");
  const planRotEl = $("planRot");

  /* 八宫方位角（自北顺时针）。九宫位置由它 + upDir 算出，
     所以「图上为北」还是「图上为南」都能自动摆对。 */
  const GONG_ANG = { 1: 0, 8: 45, 3: 90, 4: 135, 9: 180, 2: 225, 7: 270, 6: 315 };

  const COLOR_HEX = {
    "白": "#ffffff", "银": "#c3c8cd", "金": "#c9a227", "灰": "#9aa0a6",
    "黑": "#2b2b2b", "蓝": "#2e5a7a", "褐": "#8b5e3c", "咖啡": "#6f4e37",
    "黄": "#dfb02a", "红": "#b0301f", "紫": "#7d3c98", "橙": "#d9772b",
    "绿": "#3f7d4f", "青": "#2f8f83", "米": "#e8dcc0", "浅黄": "#efdf9c",
    "翠": "#3aa06b",
  };

  const WS_COLOR = { "旺": "#b0301f", "生": "#b9770e", "退": "#7d8a76",
                     "衰": "#8d8579", "死": "#4a5568", "煞": "#2f3640" };
  const LV_COLOR = { "催旺": "#b0301f", "加重": "#8b1a1a", "暂解": "#3f7d4f",
                     "反制": "#6b6459", "受制": "#b9770e", "无碍": "#6b6459",
                     "耗": "#8d8579", "中平": "#a8a094" };

  const INIT = window.__INIT__ || {};
  const state = {
    duXiang: INIT.duXiang != null ? INIT.duXiang : 180,
    buildYear: INIT.buildYear || 2015,
    buildYun: INIT.buildYun || 9,
    year: INIT.year || 2026, upDir: INIT.upDir || 0,
    tiMode: INIT.tiMode || "loose",     // 替卦四模式，见 xk_engine.tiResolve
    measure: INIT.measure || "unknown", // 向首度数的来源：compass/phone/unknown，进报告必写
    decl: INIT.decl != null ? INIT.decl : 0,   // 当地磁偏角（东正西负），输入框恒为磁读
    room: "主卧",                        // 房间评分当前查看的房型
    layers: { lp: true, yun: true, shan: true, xiang: true, year: true, color: true },
    img: { src: null, tx: 0, ty: 0, scale: 1, rot: 0, opac: 1 },
    imgLocked: false,   // 用户动过图或框之后，预置的自动贴合就不再插手
    panFade: 0.62,   // 排盘浓淡：1＝原色，0＝只剩底图与罗盘
    rect: { x: 0.22, y: 0.16, w: 0.56, h: 0.66 },
    pan: null, ana: null,
  };

  /* 机检钩子：只在 __INIT__.__test 时挂出几何函数，生产页面不暴露内部状态。
     check_app.js 靠它断言九宫摆位、格线坐标与图片旋转换算，而不只是「页面没崩」。 */
  if (INIT.__test) {
    window.__XK_GEOM__ = {
      gongCell, cellGeom, gongOf, unrot, fitRectToImage, activeRect,
      state,
      setRect(r) { state.rect = r; },
      setUpDir(d) { state.upDir = d; },
    };
  }

  /* ---------------------------------------------------------- 计算 */
  function recompute() {
    // 磁偏角：输入框里始终是「磁北读数」，这里统一折成真北再排盘。
    // 不这么做的后果——用户拖一下滑块，δ 就悄悄失效，盘变成真北、说明还写着磁读。
    const decl = state.decl || 0;
    const duTrue = (((state.duXiang + decl) % 360) + 360) % 360;
    const zuoDu = (duTrue + 180) % 360;
    const info = XK.shanByDegree(zuoDu);
    const curYun = XK.yunOfYear(state.year);
    // 替卦模式交给引擎判：模式优先于「度数自动判」，盘面与说明栏用的是同一个结论
    const ti = XK.tiResolve(state.tiMode, zuoDu, info.shan);
    const pan = XK.buildPan(info.shan, state.buildYun, {
      zuoDu: zuoDu, xiangDu: duTrue,
      jian: ti.jian == null ? info.jian : ti.jian,
      curYun: curYun, tiMode: state.tiMode,
    });
    state.duTrue = duTrue;
    state.ti = ti;
    state.pan = pan;
    state.info = info;
    state.curYun = curYun;
    state.ana = XK.analyze(pan, state.year);
    state.extra = XK.judgeExtra(pan, curYun, state.buildYear, state.year);
    state.rooms = XK.rateRooms(pan, state.year, curYun);
    renderAll();
  }

  /* ---------------------------------------------------------- 顶栏 */
  function renderHeader() {
    const p = state.pan, i = state.info;
    $("bZuo").innerHTML = `坐 <b>${p.zuo}</b> 向 <b>${p.xiang}</b>` +
      (p.jian ? ` <b style="color:#b03a2e">兼${i.jianShan}</b>` : " 下卦");
    const cy = state.curYun;
    $("bYun").innerHTML = `立极 <b>${state.buildYun}</b> 运` +
      (cy !== state.buildYun ? ` ｜ 旺衰按 <b>${cy}</b> 运` : "");
    $("bYear").innerHTML = `<b>${state.year}</b> ${state.ana.shen.gz} ｜ 年星 <b>${state.ana.shen.yearStar}</b> 入中`;
  }

  /* ---------------------------------------------------------- 九宫 */
  /* 转图条现在挂在舞台「下面」而不是舞台里（见 .stageWrap 的 flex 行）。
     好处是它永远压不到九宫格、也压不到「向 xx°」标签——九宫和罗盘按
     剩下那点高度自己排版，浮条占的是舞台外的一条。
     位置全交给布局，这里只需在换图、转屏、收起/展开后让舞台重算一次尺寸。 */
  function placeRotBar() {
    const bar = $("rotBar");
    if (!bar) return;
    // 位置全交给 flex 布局；这里只清掉早期版本可能留下的绝对定位，
    // 免得哪天从旧文件里复制过来的 inline style 跟新布局打架。
    if (bar.style.left || bar.style.top || bar.style.bottom || bar.style.position) {
      bar.style.left = bar.style.top = bar.style.bottom = bar.style.position = "";
    }
    bar.classList.remove("inside");
  }

  // 有图时九宫跟外墙框走；没图时另给一个近方形的居中框，把舞台用满
  function activeRect() {
    return state.img.src ? state.rect : (state.viewRect || state.rect);
  }

  // 屏幕位移 → 图片自身坐标系的位移。图转了以后，拖图要按反方向换算，
  // 否则手指往右拖、图却往斜里跑。
  function unrot(dx, dy, deg) {
    if (!deg) return [dx, dy];
    const a = -deg * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
    return [dx * ca - dy * sa, dx * sa + dy * ca];
  }
  function cellGeom(col, row) {
    const r = activeRect();
    return { x: r.x + r.w * col / 3, y: r.y + r.h * row / 3, w: r.w / 3, h: r.h / 3 };
  }

  // 八宫 → 屏幕 3×3 格子。先把「宫方位 − 图上为」归到最近的 45° 扇区，再取行列。
  // 这样「图上为」可以填任意度数（图纸上方不一定正对北/东/南/西），
  // 宫位只吸附到最近的扇区，不会因为 0.5° 的尾数就跳格。
  function gongCell(g) {
    if (g === 5) return { col: 1, row: 1 };
    const a = gongOf(GONG_ANG[g] - state.upDir) * Math.PI / 4;
    return { col: Math.round(Math.sin(a)) + 1, row: -Math.round(Math.cos(a)) + 1 };
  }

  function renderGrid() {
    const S = stage.getBoundingClientRect();
    if (!S.width) return;
    // 预置底图的「图贴合框」必须跟着舞台尺寸重算：载图那一刻舞台还没算上
    // 「转图/缩放」工具条，高度会差 40px 左右，图就比框高一截、尺寸标注泡进格子里。
    // 这里放在取 r 之前，重算完的 state.rect 直接用于本次排版。
    if (presetWall && state.img.src && !state.imgLocked) { alignPreset(S); applyImg(); }
    const r = state.rect;
    // 没有图就没有「外墙」可框，别在空舞台上挂个框和四个手柄
    rectEl.style.display = state.img.src ? "block" : "none";
    // 只看盘时把舞台用满：宽高比夹在 1:1.34 之内，
    // 免得在又宽又扁的窗口里退化成中间一小方块
    if (!state.img.src) {
      let w, h;
      if (state.layers.lp) {
        // 罗盘占外圈。九宫按「外接圆恰好贴住罗盘内圆」反推，
        // 这样三四层环带永远在宫格之外，一格数字都不会被压。
        const RR = Math.min(S.width, S.height) / 2 - 4;
        let side = (RR - lpStack(S, lpWantGua(S))) * Math.SQRT2;
        if (side < Math.min(S.width, S.height) * 0.50) side = (RR - lpStack(S, false)) * Math.SQRT2;
        w = h = Math.max(150, side);
      } else {
        w = S.width * 0.86; h = S.height * 0.92;
        const MAXAR = 1.34;
        if (w / h > MAXAR) w = h * MAXAR;
        else if (h / w > MAXAR) h = w / MAXAR;
      }
      state.viewRect = {
        x: (S.width - w) / 2 / S.width, y: (S.height - h) / 2 / S.height,
        w: w / S.width, h: h / S.height,
      };
    }
    rectEl.style.left = (r.x * S.width) + "px";
    rectEl.style.top = (r.y * S.height) + "px";
    rectEl.style.width = (r.w * S.width) + "px";
    rectEl.style.height = (r.h * S.height) + "px";
    placeRotBar();

    const pan = state.pan, shen = state.ana.shen;
    let html = "";
    for (let g = 1; g <= 9; g++) {
      const { col, row } = gongCell(g);
      const c = cellGeom(col, row);
      const cell = pan.cells[g];
      const ysG = shen.yearPan[g];
      const wsS = XK.wangShuai(cell.shan, state.curYun)[0];
      const wsX = XK.wangShuai(cell.xiang, state.curYun)[0];
      const [kind, cname] = XK.comboOf(cell.shan, cell.xiang);
      const isWu = ysG === 5 || cell.shan === 5 || cell.xiang === 5;

      const w = c.w * S.width, h = c.h * S.height;
      const s = Math.min(w, h);
      const numS = Math.max(11, Math.round(s * 0.165));
      const tagS = Math.max(7, Math.round(s * 0.088));
      const midS = Math.max(7.5, Math.round(s * 0.082));
      const edge = Math.max(8, Math.round(s * 0.062));
      const kindName = cname || "";

      const cls = ["cell"];
      if (isWu) cls.push("wu");
      else if (state.layers.color && kind === "凶") cls.push("bad");
      else if (state.layers.color && kind === "吉") cls.push("good");
      if (g === 5) cls.push("mid");

      html += `<div class="${cls.join(" ")}" style="left:${c.x * 100}%;top:${c.y * 100}%;` +
              `width:${c.w * 100}%;height:${c.h * 100}%">`;

      // 山星（左上）
      if (state.layers.shan && g !== 5) {
        html += `<div class="num tagS" style="left:${edge}px;top:${edge}px;font-size:${numS}px;color:${WS_COLOR[wsS]}">${cell.shan}</div>`;
        html += `<div class="nl" style="left:${edge}px;top:${edge + numS * 0.85}px;font-size:${tagS}px">山·${wsS}</div>`;
      }
      // 向星（右上）
      if (state.layers.xiang && g !== 5) {
        html += `<div class="num tagX" style="right:${edge}px;top:${edge}px;font-size:${numS}px;color:${WS_COLOR[wsX]}">${cell.xiang}</div>`;
        html += `<div class="nl" style="right:${edge}px;top:${edge + numS * 0.85}px;font-size:${tagS}px;text-align:right">向·${wsX}</div>`;
      }
      // 运星（左下）
      if (state.layers.yun) {
        html += `<div class="yunN" style="left:${edge}px;bottom:${edge * 0.6}px;font-size:${Math.min(13, Math.round(tagS * 1.5))}px">运${cell.yun}</div>`;
      }
      // 年星（右下）
      if (state.layers.year) {
        const jd = XK.liunianJudge(cell.shan === 5 ? cell.xiang : cell.shan, ysG, state.curYun)[2];
        html += `<div class="yearN" style="right:${edge}px;bottom:${edge * 0.6}px;` +
                `font-size:${Math.min(13, Math.round(tagS * 1.5))}px;color:${LV_COLOR[jd] || "#b03a2e"}">年${ysG}</div>`;
      }
      // 宫名：置顶居中；中宫特殊，仍放正中
      if (g === 5) {
        html += `<div class="gname mid" style="font-size:${midS}px"><b style="font-size:${Math.round(midS * 1.1)}px">宅心</b>` +
                `<span style="display:block;font-size:${Math.round(tagS * 1.2)}px;letter-spacing:1px">` +
                `山${cell.shan} 向${cell.xiang}</span></div>`;
      } else {
        html += `<div class="gname" style="top:${Math.max(1, Math.round(edge * 0.5))}px;` +
                `font-size:${midS}px"><b style="font-size:${Math.round(midS * 1.05)}px">${cell.gong}</b>` +
                `<span style="font-size:${Math.max(7, Math.round(midS * 0.82))}px"> ${cell.dir}</span></div>`;
        if (kindName) {
          html += `<div class="cmpname" style="font-size:${Math.min(12, Math.round(tagS * 1.15))}px;` +
                  `color:${kind === "凶" ? "#b03a2e" : "#3f7d4f"}">${kindName}</div>`;
        }
      }
      html += `</div>`;
    }
    gridEl.innerHTML = html;
    renderLuopan(S);
  }

  /* ---------------------------------------------------------- 廿四山罗盘
     仿传统罗盘，由内向外四层：八卦环 → 廿四山环 → 刻度带 → 度数标注。
     整条环画在九宫「外接圆」之外，所以任何一格的数字都不会被压住；
     坐山、向首的色块只落在最外那条刻度带里（外围两个大圆之间）。
     两套极角：环内 0° = 子 = 正北，顺时针为正；整个 <g> 再转 -upDir，
     让子山落到「图上为北」的那个方向。文字另行反向转回，环转了字仍是正的。 */
  function lpUnit(S) {
    return Math.max(18, Math.min(40, Math.min(S.width, S.height) * 0.062));
  }
  // 空间够就三层带，不够先压窄，再不够砍掉八卦环（九宫优先）
  function lpLayout(room, unit) {
    const gap = unit * 0.22, g1 = unit * 0.58, g2 = unit * 0.90,
          g3 = unit * 0.38, pad = unit * 0.54;
    const need = gap + g1 + g2 + g3 + pad;
    if (room >= need) return { gap: gap, gua: g1, shan: g2, tick: g3, pad: pad };
    const k = room / need;
    if (k >= 0.78 && g1 * k >= 19) {
      return { gap: gap * k, gua: g1 * k, shan: g2 * k, tick: g3 * k, pad: pad * k };
    }
    const need2 = gap * 0.7 + g2 + g3 + pad * 0.8;
    const k2 = Math.max(0.42, Math.min(1, room / need2));
    return { gap: gap * 0.7, gua: 0, shan: g2 * k2, tick: g3 * k2, pad: pad * 0.8 * k2 };
  }
  function lpWantGua(S) { return lpUnit(S) * 0.58 >= 19; }
  function lpStack(S, withGua) {
    const u = lpUnit(S);
    return withGua ? u * 2.62 : u * 1.96;
  }
  function polar(cx, cy, r, deg) {
    const a = deg * Math.PI / 180;
    return [cx + r * Math.sin(a), cy - r * Math.cos(a)];
  }
  const lpPolar = polar;
  // 环形扇区（圆环上的一段）
  function annPath(cx, cy, r1, r2, a0, a1) {
    const [x1, y1] = polar(cx, cy, r2, a0), [x2, y2] = polar(cx, cy, r2, a1);
    const [x3, y3] = polar(cx, cy, r1, a1), [x4, y4] = polar(cx, cy, r1, a0);
    return `M${x1.toFixed(1)} ${y1.toFixed(1)}` +
           `A${r2.toFixed(1)} ${r2.toFixed(1)} 0 0 1 ${x2.toFixed(1)} ${y2.toFixed(1)}` +
           `L${x3.toFixed(1)} ${y3.toFixed(1)}` +
           `A${r1.toFixed(1)} ${r1.toFixed(1)} 0 0 0 ${x4.toFixed(1)} ${y4.toFixed(1)}Z`;
  }
  // 环内角度 → 落在哪一宫（宫界在 22.5° + 45°k）
  function gongOf(az) {
    return Math.floor(((((az + 22.5) % 360) + 360) % 360) / 45) % 8;
  }

  function renderLuopan(S) {
    const el = $("lp");
    if (!state.layers.lp) {
      el.innerHTML = ""; el.style.display = "none";
      stage.dataset.guaRing = "0";          // 没环就没有八卦层，格子里的卦名要留着
      return;
    }
    el.style.display = "";

    const W = S.width, H = S.height;
    const box = activeRect();
    const bw = box.w * W, bh = box.h * H;
    const cx = (box.x + box.w / 2) * W, cy = (box.y + box.h / 2) * H;
    const halfDiag = Math.hypot(bw, bh) / 2;

    // 坐向标记要捅出圈外，圈外还要摆度数标签：先把这两段让出来，再反推罗盘单元尺寸。
    // 空间够就把环整体收小、四层全留；收得太小宁可砍八卦环，保廿四山可读。
    const edge = Math.min(cx, W - cx, cy, H - cy) - 6;
    const tagFsOf = u => Math.max(10, Math.min(13, u * 0.30));   // 圈外坐向标签字号
    const padSpace = u => Math.max(12, Math.min(u * 0.44, 18)) + tagFsOf(u) * 1.5;
    const uBase = lpUnit(S);
    const avail0 = Math.max(70, edge - padSpace(uBase));
    let unit = Math.min(uBase, Math.max(uBase * 1.2, avail0 - halfDiag) / 2.62);
    if (unit < 25) unit = uBase;                       // 太小就别勉强，直接砍八卦环
    const outLen = Math.max(13, Math.min(unit * 0.58, 22));   // 针尖伸出圈外的总长
    const tagFs = tagFsOf(unit);
    const tagRoom = tagFs * 1.7;
    const avail = Math.max(70, edge - outLen - tagRoom);
    // 图上框由用户拖，可能大到把整圈顶出舞台；这时环带压到图角上，也要保住整圈
    let room = avail - halfDiag;
    if (room < unit * 1.2) room = unit * 1.2;
    const lay = lpLayout(room, unit);

    let rA = halfDiag + lay.gap;             // 八卦环内圈
    let rB = rA + lay.gua;                  // 八卦环外圈 ＝ 廿四山内圈
    let rC = rB + lay.shan;                 // 廿四山外圈 ＝ 刻度带内圈
    let R = rC + lay.tick;                   // 刻度带外圈
    if (R > avail) {                        // 兜底：整圈必须留在舞台内
      const over = R - avail;
      rA = Math.max(unit * 0.9, rA - over);
      rB = rA + lay.gua; rC = rB + lay.shan; R = rC + lay.tick;
      if (R > avail) {                      // 还顶出去就整体等比缩：宁可压框，也不裁圈
        const k = avail / R;
        rA *= k; rB *= k; rC *= k; R *= k;
      }
    }

    const p = state.pan, i = state.info;
    const jianZ = (p.jian && i.jianShan) ? i.jianShan : null;
    const jianX = jianZ ? XK.opposite(jianZ) : null;
    const azZ = (XK.SHAN.indexOf(p.zuo) + 24) % 24 * 15;   // 坐山中心度数
    const azX = (azZ + 180) % 360;                          // 向首中心度数
    const sFs = Math.max(9, Math.min(17, lay.shan * 0.46));
    const gFs = Math.max(8, Math.min(15, lay.gua * 0.72));
    const dFs = Math.max(8, Math.min(12, lay.pad * 0.58));
    const up = state.upDir;
    const f = n => (+n).toFixed(1);

    // 环内文字一律反向转会正立（整组转 -upDir，字再转 +upDir 抵掉）
    const T = (x, y, size, color, str, fw) =>
      `<text x="${f(x)}" y="${f(y)}" font-size="${size.toFixed(1)}" font-weight="${fw || 400}" ` +
      `fill="${color}" text-anchor="middle" dominant-baseline="central" ` +
      `transform="rotate(${up} ${f(x)} ${f(y)})" ` +
      `style="paint-order:stroke;stroke:#fffdf6;stroke-width:1.2;stroke-linejoin:round;stroke-opacity:.9">` +
      `${str}</text>`;

    let g = "";

    // ① 底：整条环垫一层米白，户型图的墙线不会穿字
    const donut = (r1, r2) =>
      `M${f(cx)} ${f(cy - r2)}A${f(r2)} ${f(r2)} 0 1 1 ${f(cx - 0.03)} ${f(cy - r2)}Z` +
      `M${f(cx)} ${f(cy - r1)}A${f(r1)} ${f(r1)} 0 1 0 ${f(cx - 0.03)} ${f(cy - r1)}Z`;
    g += `<path d="${donut(rA, R)}" fill="#fffdf6" fill-opacity=".66" fill-rule="evenodd"/>`;

    // ② 八卦环（后天八卦，0°＝坎）
    if (lay.gua >= 11) {
      const GUA = ["坎", "艮", "震", "巽", "离", "坤", "兑", "乾"];
      const gZ = gongOf(azZ), gX = gongOf(azX);
      for (let k = 0; k < 8; k++) {
        const a0 = k * 45 - 22.5;
        let fill = k % 2 ? "#ece3cc" : "#fdfaf1", fo = 0.42;
        if (k === gZ) { fill = "#2e5a7a"; fo = 0.13; }
        else if (k === gX) { fill = "#b03a2e"; fo = 0.13; }
        g += `<path d="${annPath(cx, cy, rA, rB, a0, a0 + 45)}" fill="${fill}" ` +
             `fill-opacity="${fo}" stroke="#cfbe95" stroke-width=".55" stroke-opacity=".8"/>`;
        const [x, y] = lpPolar(cx, cy, (rA + rB) / 2, k * 45);
        let col = "#6d6558", fw = 400;
        if (k === gZ) { col = "#1f4460"; fw = 700; }
        else if (k === gX) { col = "#8c2418"; fw = 700; }
        g += T(x, y, gFs, col, GUA[k], fw);
      }
    }

    // ③ 廿四山环
    for (let k = 0; k < 24; k++) {
      const ch = XK.SHAN[k], a0 = k * 15 - 7.5;
      let fill = k % 2 ? "#ece3cc" : "#fdfaf1", fo = 0.42;
      if (ch === p.zuo) { fill = "#2e5a7a"; fo = 0.15; }
      else if (ch === p.xiang) { fill = "#b03a2e"; fo = 0.15; }
      else if (ch === jianZ) { fill = "#2e5a7a"; fo = 0.07; }
      else if (ch === jianX) { fill = "#b03a2e"; fo = 0.07; }
      g += `<path d="${annPath(cx, cy, rB, rC, a0, a0 + 15)}" fill="${fill}" ` +
           `fill-opacity="${fo}" stroke="#cfbe95" stroke-width=".55" stroke-opacity=".8"/>`;
    }
    for (let k = 0; k < 24; k++) {
      const ch = XK.SHAN[k], [x, y] = lpPolar(cx, cy, (rB + rC) / 2, k * 15);
      let col = "#4a453e", fw = 400;
      if (ch === p.zuo) { col = "#1f4460"; fw = 700; }
      else if (ch === p.xiang) { col = "#8c2418"; fw = 700; }
      else if (ch === jianZ) { col = "#3d6b8a"; fw = 600; }
      else if (ch === jianX) { col = "#b0574c"; fw = 600; }
      g += T(x, y, sFs, col, ch, fw);
    }

    // ④ 刻度带：坐向色块只在这一层（外围两个大圆之间）
    g += `<path d="${annPath(cx, cy, rC, R, 0, 360)}" fill="#f6efdd" fill-opacity=".55"/>`;
    const block = (a, fill, fo, stroke) =>
      `<path d="${annPath(cx, cy, rC + 0.6, R - 0.6, a - 7.5, a + 7.5)}" fill="${fill}" ` +
      `fill-opacity="${fo}" stroke="${stroke}" stroke-width="1" stroke-opacity=".9"/>`;
    if (jianZ) {
      g += block((XK.SHAN.indexOf(jianZ) * 15 + 360) % 360, "#2e5a7a", 0.16, "#8fa9bd");
      g += block((XK.SHAN.indexOf(jianX) * 15 + 360) % 360, "#b03a2e", 0.16, "#cf9c93");
    }
    g += block(azZ, "#2e5a7a", 0.34, "#1f4460");
    g += block(azX, "#b03a2e", 0.36, "#8c2418");

    // ⑤ 刻度：每 3° 一格（分金一格），每 15° 加长
    if (lay.tick >= 7) {
      for (let d = 0; d < 360; d += 3) {
        const major = d % 15 === 0;
        const [x1, y1] = lpPolar(cx, cy, R - 0.6, d);
        const [x2, y2] = lpPolar(cx, cy, R - lay.tick * (major ? 0.60 : 0.30), d);
        g += `<line x1="${f(x1)}" y1="${f(y1)}" x2="${f(x2)}" y2="${f(y2)}" ` +
             `stroke="#a8842c" stroke-width="${major ? 0.85 : 0.55}" stroke-opacity="${major ? .7 : .5}"/>`;
      }
    }

    // ⑥ 四个圆：外两个是这道带的正界，画重些
    const circ = (r, w, op) =>
      `<circle cx="${f(cx)}" cy="${f(cy)}" r="${f(r)}" fill="none" stroke="#a8842c" ` +
      `stroke-width="${w}" stroke-opacity="${op}"/>`;
    g += circ(rA, 0.9, .55) + circ(rB, 1.1, .7) + circ(rC, 1.7, .85) + circ(R, 1.7, .85);

    // ⑦ 圈外刻度：每 45° 一个度数；坐向那两处由针尾标签代劳
    const angDist = (a, b) => { const x = ((a - b) % 360 + 360) % 360; return x > 180 ? 360 - x : x; };
    const azZr = (state.duXiang + 180) % 360;   // 坐山实际度数（针指向真实角度，不是山心）
    const azXr = ((state.duXiang % 360) + 360) % 360;
    const padR = R + lay.pad * 0.52;
    if (lay.pad >= 12) {
      for (let k = 0; k < 8; k++) {
        const a = k * 45;
        if (angDist(a, azZr) < 11 || angDist(a, azXr) < 11) continue;
        const [x, y] = lpPolar(cx, cy, padR, a);
        g += T(x, y, dFs, "#8a6a2a", a + "°", 600);
      }
    }

    // ⑧ 坐向轴：向首＝箭头，坐山＝钉子头；两者都捅出圈外，圈外标出实际度数
    //    舞台实在挤时，宁可少伸一点，也不能让针或标签出界被裁
    const tipR = Math.min(R + outLen, Math.max(R, edge - tagFs * 1.9));
    const hdX = Math.max(14, outLen * 0.92);  // 箭头长度（余下的部分是露在圈外的杆）
    const hdZ = Math.max(11, hdX * 0.66);     // 箭头底半宽 / 钉头半宽
    const nW = Math.max(3.2, Math.min(unit * 0.085, 4.6));   // 针杆粗细
    const ax = (ang, body) =>
      `<g transform="rotate(${ang.toFixed(2)} ${f(cx)} ${f(cy)})">${body}</g>`;

    // 向：杆 + 实心三角箭头，尖端落在圈外。先描一圈白边——压在户型图上也能看清
    g += ax(azXr,
      `<line x1="${f(cx)}" y1="${f(cy - 4)}" x2="${f(cx)}" y2="${f(cy - tipR + hdX * 0.86)}" ` +
      `stroke="#fffdf6" stroke-width="${f(nW + 3)}" stroke-opacity=".80" stroke-linecap="round"/>` +
      `<line x1="${f(cx)}" y1="${f(cy - 4)}" x2="${f(cx)}" y2="${f(cy - tipR + hdX * 0.86)}" ` +
      `stroke="#b03a2e" stroke-width="${f(nW)}" stroke-opacity=".95" stroke-linecap="round"/>` +
      `<polygon points="${f(cx - hdZ)},${f(cy - tipR + hdX)} ` +
      `${f(cx + hdZ)},${f(cy - tipR + hdX)} ${f(cx)},${f(cy - tipR)}" ` +
      `fill="#b03a2e" fill-opacity=".96" stroke="#fffdf6" stroke-width="1.8" stroke-linejoin="round"/>`);

    // 坐：杆 + 横扁钉帽（钉子头），帽顶也在圈外
    g += ax(azZr,
      `<line x1="${f(cx)}" y1="${f(cy - 4)}" x2="${f(cx)}" y2="${f(cy - tipR)}" ` +
      `stroke="#fffdf6" stroke-width="${f(nW + 3)}" stroke-opacity=".80" stroke-linecap="round"/>` +
      `<line x1="${f(cx)}" y1="${f(cy - 4)}" x2="${f(cx)}" y2="${f(cy - tipR)}" ` +
      `stroke="#2e5a7a" stroke-width="${f(nW)}" stroke-opacity=".78" stroke-linecap="round"/>` +
      `<line x1="${f(cx - hdZ)}" y1="${f(cy - tipR)}" x2="${f(cx + hdZ)}" y2="${f(cy - tipR)}" ` +
      `stroke="#fffdf6" stroke-width="${f(hdZ * 0.72)}" stroke-linecap="round"/>` +
      `<line x1="${f(cx - hdZ)}" y1="${f(cy - tipR)}" x2="${f(cx + hdZ)}" y2="${f(cy - tipR)}" ` +
      `stroke="#2e5a7a" stroke-width="${f(hdZ * 0.56)}" stroke-linecap="round" stroke-opacity=".95"/>`);

    // 度数标签：贴着针尾外侧，按屏幕方位决定左右对齐，避免压住中心内容
    // 整幅图被 rotate(-up) 转过，位置要用方位角算；文字本身再转回来，保持水平可读
    const tagR = Math.min(tipR + Math.max(10, tagFs * 1.05), edge - tagFs * 0.9);
    const tag = (ang, word, deg, col) => {
      const [x, y] = lpPolar(cx, cy, tagR, ang);
      const sx = Math.sin(((ang - up) % 360) * Math.PI / 180);
      const anchor = Math.abs(sx) < 0.34 ? "middle" : (sx > 0 ? "start" : "end");
      const txt = `${word}${fmtDu(deg)}°`;
      return `<text x="${f(x)}" y="${f(y)}" font-size="${f(tagFs)}" font-weight="700" ` +
        `fill="${col}" text-anchor="${anchor}" dominant-baseline="central" ` +
        `transform="rotate(${up} ${f(x)} ${f(y)})" ` +
        `style="paint-order:stroke;stroke:#fffdf6;stroke-width:2.6;` +
        `stroke-linejoin:round;stroke-opacity:.95">${txt}</text>`;
    };
    g += tag(azZr, "坐", azZr, "#1f4460");
    g += tag(azXr, "向", azXr, "#8c2418");
    g += `<circle cx="${f(cx)}" cy="${f(cy)}" r="2.8" fill="#2a2724" fill-opacity=".7"/>`;

        el.setAttribute("width", W);
    el.setAttribute("height", H);
    el.setAttribute("viewBox", `0 0 ${W} ${H}`);
    el.innerHTML = `<g transform="rotate(${-up} ${f(cx)} ${f(cy)})">${g}</g>`;
    // 环上画了八卦层，就不能让格子再重复一遍卦名；层被砍掉时自动放回来
    stage.dataset.guaRing = lay.gua >= 11 ? "1" : "0";
  }

  /* ---------------------------------------------------------- 卡片 */
  /* 格局细目：地运入囚 / 合十 / 城门 / 伏吟反吟 / 三般与打劫条件。
     这几项以前只有 references 里有文字，盘面上看不到，用户得自己推。 */
  function extraHtml() {
    const ex = state.extra;
    if (!ex) return "";
    const dy = ex.diYun, rq = ex.ruQiu, hs = ex.heShi;
    const cm = ex.chengMen, fy = ex.fuYin, sb = ex.sanBan, dj = ex.daJie;
    const rows = [];

    // 四格局全靠外局兑现，盘面只给「格」。这里列核验清单，不代人判——
    // 现代住宅最常见的「向首夹走廊」，正是让双星会向落空的那一格。
    const EXT = {
      "双星会向": ["向前宜「水外有山」：明堂能停气，远处有楼或案山可关。",
                   "向首若被走廊夹、对门或实墙堵，格成而局不就，降为平顺，财气减半。"],
      "双星会坐": ["坐后宜「山外有水」：后有实靠，再后有水或空地。",
                   "若坐后临街、临水而无靠，丁星无收，旺丁落空。"],
      "旺山旺向": ["须坐后实（楼、厚墙、山）、向前空（水、明堂、开阔）两者兼备。",
                   "缺一即成空局；前端被走廊夹，等同向前堵。"],
      "上山下水": ["本主损丁破财；若外局恰为「坐空朝满」（后临水、前见山）反成吉局。",
                   "这一条必须实地核，不能只按盘面断凶。"],
    };
    const pk = state.pan && state.pan.pattern ? state.pan.pattern.key : "";
    if (EXT[pk]) {
      rows.push(["外局", `<span class="tag n">须现场核</span>` +
        EXT[pk].map(x => `<span class="sm2">· ${x}</span>`).join("<br>")]);
    }

    if (dy.immediate) {
      rows.push(["地运", `<span class="tag r">当运即囚</span>向星 <b>${dy.qiuYun}</b> ` +
        `入中之数即立极令星，地运不出一运。<span class="sm2">${dy.note}。` +
        `这一条只在替卦出现，各家对「替得令星」的吉凶看法不一，别当定论用。</span>`]);
    } else if (dy.years == null) {
      rows.push(["地运", `<span class="tag n">不计</span>向星 <b>${dy.qiuYun}</b> 入中，` +
        `五黄不论囚。<span class="sm2">${dy.note}</span>`]);
    } else {
      const st = rq.reached ? `<span class="tag r">已入囚</span>` : `<span class="tag g">未入囚</span>`;
      rows.push(["地运", `${st}共 <b>${dy.years}</b> 年，<b>${dy.qiuYun}</b> 运入囚` +
        (rq.year != null ? `（约 <b>${rq.year}</b> 年）` : "") +
        `。<span class="sm2">${dy.note}。入囚之后向首之气被困，须靠收水、通风把气引出去，` +
        `不宜再加封闭。</span>`]);
    }

    if (hs.kind) {
      const t = hs.kind === "对宫合十" ? "n" : "g";
      rows.push(["合十", `<span class="tag ${t}">${hs.kind}</span>${hs.note}`]);
    } else {
      rows.push(["合十", `<span class="tag n">无</span><span class="sm2">九宫山、向星与运星皆不成合十。` +
        `合十是通气格，一运九运无旺山旺向时偶可代偿，但不是吉格本身。</span>`]);
    }

    if (cm.zheng) {
      const z = cm.zheng, f = cm.fu;
      const cls = v => v === "可开可纳" ? "g" : "n";
      rows.push(["城门", `正城门 <b>${z.gongName}宫${z.shan}山</b>` +
        `<span class="tag ${cls(z.verdict)}">${z.verdict}</span><br>` +
        (f ? `副城门 <b>${f.gongName}宫${f.shan}山</b>` +
             `<span class="tag ${cls(f.verdict)}">${f.verdict}</span><br>` : "") +
        `<span class="sm2">${z.gongName}宫${z.why}。${cm.note}</span>`]);
    }

    const fyHit = [["运盘", fy.yun], ["山盘", fy.shan], ["向盘", fy.xiang]]
      .filter(x => x[1]);
    if (fyHit.length) {
      rows.push(["伏反吟", fyHit.map(x => `<b>${x[0]}${x[1]}</b>`).join("、") +
        `<span class="sm2">　${fyHit[0][1] === "伏吟"
          ? "气机凝滞，事情推不动；该宫不宜作主门与主通道。"
          : "动荡反复，计划改了又改；该宫不宜久居、不宜签重要合约。"}</span>`]);
    } else {
      rows.push(["伏反吟", `<span class="tag n">无</span><span class="sm2">三盘皆不与元旦盘重合或合十。</span>`]);
    }

    rows.push(["三般", `<span class="sm2">运 <b>${sb.trio[0]}</b>→${sb.fumu[0]}／` +
      `山 <b>${sb.trio[1]}</b>→${sb.fumu[1]}／向 <b>${sb.trio[2]}</b>→${sb.fumu[2]}` +
      `　（父母三般分组）</span><br>` +
      `<span class="sm2">${sb.note}</span>`]);

    rows.push(["打劫", `<span class="sm2">向首 <b>${dj.xiangGongName}宫</b>` +
      `（${dj.atLiKan ? "在离坎" : "不在离坎"}）　双星到向 <b>${dj.shuangXingDaoXiang ? "是" : "否"}</b></span><br>` +
      `<span class="sm2">${dj.note}</span>`]);

    if (state.decl) {
      const d = state.decl, dir = d > 0 ? "东偏" : "西偏";
      rows.push(["磁偏", `<span class="sm2">当地磁偏角 <b>${d > 0 ? "+" : ""}${d}°</b>（${dir}）　` +
        `磁读 <b>${Math.round(state.duXiang * 10) / 10}°</b> → ` +
        `真北 <b>${Math.round(state.duTrue * 10) / 10}°</b>　本盘按<b>真北</b>口径排</span><br>` +
        `<span class="sm2">拖动度数会重新折算；三盘（地／人／天）的 7.5° 是盘内刻度错位，与磁偏角无关，不作改正用。</span>`]);
    }

    let h = `<div class="ex" id="exBox"><div class="h" id="exHd">格局细目` +
      `<span class="arw">▾</span></div><div class="b">`;
    rows.forEach(r => {
      h += `<div class="exRow"><div class="k">${r[0]}</div><div class="v">${r[1]}</div></div>`;
    });
    h += `</div></div>`;
    return h;
  }

  /* 房间评分：把「这方位适合做什么」变成可排序的分数。
     ⚠️ 规则是本技能自订（今人），不是古法，权重写在 references/08。 */
  function roomsHtml() {
    const rr = state.rooms;
    if (!rr) return "";
    const names = XK.ROOMS.map(r => r[0]);
    const cls = { "优": "lvA", "良": "lvB", "可": "lvC", "慎": "lvD", "忌": "lvE" };
    const col = { "优": "#2d6a4f", "良": "#4a6b47", "可": "#8d8579",
                  "慎": "#b9770e", "忌": "#a4302a" };
    const list = rr.rows.map(r => ({ g: r.g, gong: r.gong, dir: r.dir,
                                     shan: r.shan, xiang: r.xiang, wsS: r.wsS,
                                     wsX: r.wsX, s: r.rooms[state.room] }))
      .sort((a, b) => b.s.score - a.s.score);

    let h = `<div class="rooms"><div class="hd3"><span class="t">房间评分</span>` +
      `<select id="roomPick">` +
      names.map(n => `<option value="${n}"${n === state.room ? " selected" : ""}>${n}</option>`).join("") +
      `</select></div>`;
    h += `<table class="rtab"><tr><th>宫位</th><th>山/向</th><th colspan="2">分数</th><th></th></tr>`;
    list.forEach(r => {
      const s = r.s;
      h += `<tr><td>${r.gong}<span class="sm2" style="color:var(--sub)"> ${r.dir}</span></td>` +
        `<td>${r.shan}·${r.xiang}</td>` +
        `<td class="n" style="color:${col[s.level]}">${s.score.toFixed(0)}</td>` +
        `<td><div class="bar"><i style="width:${s.score}%;background:${col[s.level]}"></i></div></td>` +
        `<td class="${cls[s.level]}">${s.level}</td></tr>`;
    });
    h += `</table>`;
    h += `<p class="fin">分数＝山向旺衰（人丁／财禄）＋两星组合吉凶＋本年加减−五黄罚，` +
      `按房型配权重。<b>只用于同一张盘内排序</b>，不可跨盘比。` +
      `卫浴、储物以压凶为用，凶星落此不扣分。权重见 references/08，属本技能自订，非古法。</p>`;
    h += `</div>`;
    return h;
  }

  function renderCards() {
    const rows = state.ana.rows;
    const order = [1, 8, 3, 4, 9, 2, 7, 6, 5];
    const byG = {};
    rows.forEach(r => { byG[r.g] = r; });

    const s = state.ana.shen;
    let html = "";

    // 汇总
    html += `<div class="sum"><div class="t">本年提要 · ${state.year} ${s.gz}</div>`;
    html += `<div class="l">格局：<b>${state.pan.pattern.key}</b>`;
    if (state.curYun !== state.buildYun) {
      const [w] = XK.wangShuai(state.buildYun, state.curYun);
      html += ` <span>（${state.buildYun}运当令星现已${w}）</span>`;
    }
    html += `</div>`;
    html += `<div class="l">可用方位：<span class="g">${state.ana.good.join("、") || "无"}</span></div>`;
    html += `<div class="l">宜避方位：<span>${state.ana.bad.join("、") || "无"}</span></div>`;
    html += `<div class="l">年五黄：<span>${s.wuHuangDir}</span>　太岁：${s.taiSui}　三煞：${s.sanSha.join("")}</div>`;
    html += `<div class="l" style="color:var(--sub);font-size:11.5px;margin-top:5px">` +
            `同一宫的山星、向星可能判读相反；两处并列时以「可用」为主，「宜避」那一面绕开即可。</div>`;
    html += `</div>`;

    html += extraHtml();

    order.forEach(g => {
      const r = byG[g];
      if (!r) return;
      const adv = r.adv;
      const isZuo = g === state.pan.gZuo, isXiang = g === state.pan.gXiang;
      const mark = isZuo ? "坐宫" : isXiang ? "向宫" : "";
      const lvColor = LV_COLOR[adv.yearLv] || "#6b6459";

      html += `<div class="card">`;
      html += `<div class="hd2"><span class="loc">${r.gong}宫${mark ? " · " + mark : ""}</span>` +
              `<span class="dir">${r.dir}</span>` +
              `<span class="lv" style="color:${lvColor}">${adv.yearLv || "—"}</span></div>`;
      html += `<div class="bd">`;

      html += `<div class="stars">` +
        `<span>山星 <b style="color:${WS_COLOR[r.wsS]}">${r.shan}</b>${r.wsS}</span>` +
        `<span>向星 <b style="color:${WS_COLOR[r.wsX]}">${r.xiang}</b>${r.wsX}</span>` +
        `<span>运${r.yun}</span>` +
        `<span style="color:#b03a2e">年${r.ys}</span></div>`;

      // 颜色 chips
      html += `<div class="chips">`;
      adv.chips.forEach(ch => {
        const names = String(ch.v).split(/[·、\/]/).filter(Boolean);
        names.forEach(n => {
          const hex = COLOR_HEX[n.trim()] || "#ddd";
          html += `<span class="chip ${ch.k}"><i class="sw" style="background:${hex}"></i>${n.trim()}</span>`;
        });
      });
      html += `</div>`;

      adv.lines.forEach(l => { html += `<div class="note">${l}</div>`; });

      if (r.isWuHuang) {
        html += `<div class="yrline" style="color:#b03a2e"><b>本年五黄到此</b>：忌动土、忌修造、忌久坐。</div>`;
      }
      if (adv.taboo.length) {
        html += `<ul class="tab">` + adv.taboo.map(t => `<li>${t}</li>`).join("") + `</ul>`;
      }
      html += `</div></div>`;
    });

    html += roomsHtml();

    $("cards").innerHTML = html;

    // 细目块与房型下拉都是重新生成的，事件要在这里重新挂
    const eh = $("exHd");
    if (eh) eh.addEventListener("click", () => $("exBox").classList.toggle("collapsed"));
    const rp = $("roomPick");
    if (rp) rp.addEventListener("change", e => {
      state.room = e.target.value;
      renderCards();
    });
  }

  function renderAll() { renderHeader(); renderGrid(); renderCards(); syncUI(); }

  /* ---------------------------------------------------------- 同步 UI 文本 */
  function fmtDu(d) { return (Math.round(d * 10) / 10).toFixed(1); }

  // 某山覆盖的度数区间（每山 15°，中心 ±7.5°）
  function shanRange(shan) {
    const c = XK.SHAN_CENTER[shan];
    return [((c - 7.5) % 360 + 360) % 360, (c + 7.5) % 360];
  }

  /* 改度数之后的排盘说明。要回答三个问题：
     ① 度数落在哪一山、偏多少；② 是下卦还是兼向、三闸过不过；
     ③ 换没换替星、整盘跟下卦盘比哪几宫动了。 */
  function renderAnaBox() {
    const p = state.pan, i = state.info;
    const off = Math.round(i.off * 10) / 10;
    const offTxt = (off > 0 ? "+" : "") + off;
    const [loX, hiX] = shanRange(i.xiang), [loZ, hiZ] = shanRange(p.zuo);
    const d = (p.jianDiag && p.jianDiag.zuo) || { kind: "未定", notes: [] };
    const dOk = d.ok === true;

    // ---- 标签：下卦 / 兼向·可用 / 兼向·不宜用（细目写在正文，别挤标题）
    const forced = state.ti && /^强制/.test(state.ti.kind || "");
    let tag, tagC;
    if (!p.jian) { tag = forced ? "强制下卦" : "下卦正向"; tagC = "#4a6b47"; }
    else {
      tag = dOk ? (forced ? "强制替卦·可用" : "兼向·可用")
                : (d.kind === "未定" ? "兼向·待核" : "兼向·不宜用");
      tagC = dOk ? "#4a6b47" : "#b03a2e";
    }
    const el = $("anaTag");
    el.textContent = tag;
    el.style.color = tagC;

    // ---- 第一段：度数→山
    let h = `<p class="ln">向首 <b>${fmtDu(state.duXiang)}°</b> → <b>${i.xiang}</b> 山
      <span class="gray">${fmtDu(loX)}–${fmtDu(hiX)}°</span><br>
      坐山 <b>${fmtDu((state.duXiang + 180) % 360)}°</b> → <b>${p.zuo}</b> 山
      <span class="gray">${fmtDu(loZ)}–${fmtDu(hiZ)}°</span>，偏 <b>${offTxt}°</b>
      ${p.jian ? `<span class="warn">→ 成兼${i.jianShan}</span>` : ""}</p>`;

    // ---- 测量方式：这个度数敢不敢用来判下卦／替卦，全看它从哪来
    const MEA = {
      compass: ["罗盘", "±1°", "可直接判下卦／替卦"],
      phone: ["手机指南针", "±5–10°", "误差与 4.5° 兼向阈值同量级，压分界时不要据此定替卦"],
      unknown: ["未测／估算", "不可核", "结论只能当示意，不能当实测"],
    };
    const me = MEA[state.measure] || MEA.unknown;
    h += `<p class="ln"><span class="gray">测量方式：<b>${me[0]}</b>（${me[1]}）—— ${me[2]}</span></p>`;

    // ---- 第二段：三层入中
    const mk = (name, yunStar, inNow, base, shun) => {
      const chg = inNow !== yunStar
        ? `<span class="warn">${yunStar}→${inNow}</span> <span class="gray">${base}替</span>`
        : `${inNow}${p.jian ? ' <span class="gray">不替</span>' : ""}`;
      return `<tr><td>${name}</td><td class="n">${chg}</td><td>${shun ? "顺" : "逆"}</td></tr>`;
    };
    h += `<table>
      <tr><th>层</th><th>入中星</th><th>顺逆</th></tr>
      <tr><td>运盘</td><td class="n">${p.yun}</td><td>顺</td></tr>
      ${mk("山星", p.yunStarZuo, p.shanIn, p.shanBase, p.shanShun)}
      ${mk("向星", p.yunStarXiang, p.xiangIn, p.xiangBase, p.xiangShun)}
    </table>
    <span class="sm">顺逆按「入中星本位山」定：山星本位 <b>${p.shanBase}</b>、向星本位
      <b>${p.xiangBase}</b>。兼向只换<b>入中之数</b>，不换顺逆。</span>`;

    // ---- 第三段：盘面到底动没动（这是最多人以为「没刷新」的地方）
    if (!p.jian) {
      h += `<p class="ln" style="margin-top:6px"><span class="gray">下卦盘<b>只认山、不认度数</b>：
        向首落在 ${i.xiang} 山这 15° 内，怎么改盘面都不变。</span></p>`;
      if (Math.abs(i.off) >= 3.5) {
        h += `<p class="ln"><span class="warn">已偏 ${offTxt}°，离兼向界 4.5° 只剩
          ${fmtDu(4.5 - Math.abs(i.off))}°</span><span class="sm">测量误差就有这个量级。
          建议下卦、替卦各排一张，拿已发生的事对盘取准。</span></p>`;
      }
    } else {
      // 跟同一条坐向的下卦盘逐宫比
      const base = XK.buildPan(p.zuo, p.yun, { curYun: state.curYun });
      const chg = [];
      for (let g = 1; g <= 9; g++) {
        const a = base.cells[g], b = p.cells[g];
        if (a.shan !== b.shan || a.xiang !== b.xiang) chg.push(b.gong);
      }
      if (chg.length) {
        h += `<p class="ln" style="margin-top:6px">与下卦盘逐宫对照：<b>${chg.length} 宫</b>的星换了
          <span class="gray">（${chg.join("、")}）</span>。</p>`;
      } else {
        h += `<p class="ln" style="margin-top:6px"><span class="gray">两层都「不替」，整盘与下卦盘
          <b>完全一致</b>——起过替卦却看不出变化，是替卦里正常的一种，不是没生效。</span></p>`;
      }
      if (d.notes && d.notes.length) {
        h += `<p class="ln" style="margin-top:4px"><span class="${dOk ? "good" : "warn"}">兼向三闸：
          ${dOk ? "✓ 可用" : "✗ " + (d.kind === "未定" ? "待核" : d.kind)}</span>
          <span class="sm">${d.notes.join("；")}</span></p>`;
      }
    }
    if (forced) {
      h += `<p class="ln" style="margin-top:6px"><span class="warn">当前为「${state.ti.kind}」模式</span>
        <span class="sm">——起不起替卦由你定，不看度数；但兼向三闸（出卦／阴阳差错／空亡）
        仍照判，不过闸的向不宜实用。</span></p>`;
    }
    // ---- 收尾：这一条最常被误解成「没反应」
    h += `<p class="ln" style="margin-top:7px;padding-top:6px;
      border-top:1px dashed rgba(220,211,192,.85)"><span class="sm">
      九宫格子钉在<b>罗盘方位</b>上（默认上＝北），改坐向<b>不会转动格子</b>，
      变的只是格里的星；只有载图后改「图上为」才会转格子。</span></p>`;
    $("anaBd").innerHTML = h;
  }

  function syncUI() {
    const i = state.info;
    renderAnaBox();

    // 替卦模式：下拉与说明栏都跟着引擎的结论走，避免「选了严派、说明还按宽派讲」
    const tiEl = $("tiMode");
    if (tiEl && tiEl.value !== state.tiMode) tiEl.value = state.tiMode;
    const hTi = $("hTi");
    if (hTi && state.ti) {
      hTi.innerHTML = state.ti.note +
        `<br>宽 ±4.5° 是沈氏软件常用值，严 ±3° 依《沈氏玄空学》原文。` +
        `偏 3°–4.5° 这一段两派结论相反；拿不准就下卦、替卦各排一张，用已发生的事对盘取准。`;
    }

    const s = state.ana.shen;
    $("hYear").innerHTML = `<b>${s.gz}</b> 年，年星 <b>${s.yearStar}</b> 入中顺飞；` +
      `五黄到 <b>${s.wuHuangDir}</b>，太岁 <b>${s.taiSui}</b>，三煞 <b>${s.sanSha.join("")}</b>。`;

    // 测量方式：下拉、提示与说明栏三处必须一致，报告里写的是这个值
    const meEl = $("measure");
    if (meEl && meEl.value !== state.measure) meEl.value = state.measure;
    const hMe = $("hMeasure");
    if (hMe) {
      hMe.innerHTML = state.measure === "compass"
        ? "罗盘直读磁北，误差 ±1°。度数可直接用于判下卦／替卦。"
        : state.measure === "phone"
          ? "手机指南针误差 ±5–10°，且多数已折真北。<b>压分界时不要据此定替卦</b>，须换罗盘复测。"
          : "还没测或只是估的：<b>结论只能当示意</b>，不能当实测结果对外讲。";
    }

    // 滑块与数字框互同步。
    // 关键：正在编辑的那个框一律不回写——否则输入「1」会被立刻改成「1.0」，
    // 光标跳到末尾，接着敲「9」就变成「1.09」，度数永远输不进去。
    const focused = document.activeElement;
    const setVal = (el, v) => {
      if (el === focused) return;
      if (el.value !== String(v)) el.value = v;
    };
    setVal($("duSlider"), state.duXiang);
    setVal($("duXiang"), fmtDu(state.duXiang));
    setVal($("duZuo"), fmtDu((state.duXiang + 180) % 360));
    setVal($("declIn"), String(Math.round(state.decl * 10) / 10));
    setVal($("buildYun"), state.buildYun);
    setVal($("buildYear"), state.buildYear);
    setVal($("year"), state.year);
    setVal($("upDeg"), state.upDir);
    const rv = (state.img.rot > 0 ? "+" : "") + state.img.rot + "°";
    if ($("rotV")) $("rotV").textContent = rv;
    if ($("rotV2")) $("rotV2").textContent = rv;
    if ($("rotBarV")) $("rotBarV").textContent = rv;
    if ($("rotBarS") && document.activeElement !== $("rotBarS")) {
      $("rotBarS").value = Math.round(state.img.rot);
    }
    if ($("panFade") && document.activeElement !== $("panFade")) {
      $("panFade").value = Math.round(state.panFade * 100);
    }
    syncRotBarLabel(rv);
    $("scaleV").textContent = Math.round(state.img.scale * 100) + "%";
    // 调试用：把关键尺寸挂到 body，便于排查布局错位（不影响界面）
    document.body.dataset.dbg =
      `win=${window.innerWidth} stage=${stage.clientWidth}x${stage.clientHeight} ` +
      `wrap=${stage.parentNode.clientWidth} rect=${state.rect.w.toFixed(3)}x${state.rect.h.toFixed(3)} ` +
      `body=${document.body.scrollWidth}`;

    $("hintDrag").textContent = state.img.src
      ? "拖空白处移动图片　·　拖方框移动外墙　·　拖四角改大小"
      : "没载图也能看盘。要叠户型图点右上「上传图」，或把图片拖进来 / Ctrl+V 粘贴";
  }


  /**
   * 等舞台真正完成布局。getBoundingClientRect 在 display:none 或
   * 首帧之前会返回 300×150 这种默认值，直接拿去算框会把九宫压成窄条。
   */
  function whenStageReady(cb, tries) {
    tries = tries == null ? 12 : tries;
    const S = stage.getBoundingClientRect();
    if (S.width > 80 && S.height > 80) { cb(S); return; }
    if (tries <= 0) { cb(S); return; }
    requestAnimationFrame(() => whenStageReady(cb, tries - 1));
  }

  /** 按图片宽高比自动定框，使外墙与格子边框贴合 */
  function fitRectToImage(iw, ih, S) {
    S = S || stage.getBoundingClientRect();
    if (!iw || !ih || S.width < 80 || S.height < 80) return false;
    const ratio = iw / ih;              // 图片宽 / 高
    let rw = 0.62;
    let rh = rw * S.width / (ratio * S.height);
    if (rh > 0.86) { rh = 0.86; rw = rh * ratio * S.height / S.width; }
    if (rw > 0.88) { rw = 0.88; rh = rw * S.width / (ratio * S.height); }
    state.rect = { x: (1 - rw) / 2, y: (1 - rh) / 2, w: rw, h: rh };
    return true;
  }

  /* ---------------------------------------------------------- 图片变换 */
  /* 旋转只作用在图片上，外墙框纹丝不动 —— 框是参照物。
     转到「墙线与框的四条边平行且贴合」就算对齐，这是这个动作的全部意义；
     框要是跟着一起转，就等于什么都没转。
     轴取图片中心（= 舞台中心 + 平移量）：绕自身中心转，拖图、拖框都不会让画面跳。 */
  function syncRot() {
    const im = state.img;
    const rot = im.rot || 0;
    planRotEl.style.transformOrigin =
      `calc(50% + ${im.tx}px) calc(50% + ${im.ty}px)`;
    planRotEl.style.transform = rot ? `rotate(${rot}deg)` : "";
    rectEl.style.transform = "";
    stage.style.setProperty("--rot", rot + "deg");
  }

  /* ---------------------------------------------------------- 排盘浓淡
     户主关心的是「这间卧室落在哪个宫」，不是满屏星星数字。
     所以把九宫格拆成三层分别给量：底色 / 格线 / 文字。
     文字留一个下限（0.42），淡到底也还能读出山向星——不然就成了瞎淡。 */
  function applyPanFade() {
    // 没底图时「淡一点好让底图透出来」这件事不存在，直接满浓度，
    // 否则空盘会灰得没道理、还让人以为排盘坏了
    const f = state.img.src ? Math.max(0, Math.min(1, state.panFade)) : 1;
    const set = (k, v) => stage.style.setProperty(k, v.toFixed(3));
    set("--bgA", 0.30 * f);
    set("--bdA", 0.18 + 0.54 * f);
    set("--wuA", 0.38 * f);
    set("--wuBdA", 0.35 + 0.45 * f);
    set("--badA", 0.30 * f);
    set("--goodA", 0.28 * f);
    set("--inkOp", 0.42 + 0.58 * f);
    if ($("panFadeV")) $("panFadeV").textContent = Math.round(state.panFade * 100) + "%";
  }

  function applyImg() {
    const im = state.img;
    if (!im.src) {
      imgEl.style.display = "none";
      planRotEl.style.transform = "";
      rectEl.style.transform = "";
      stage.style.removeProperty("--rot");
      return;
    }
    imgEl.style.display = "block";
    imgEl.style.opacity = im.opac;
    imgEl.style.transform =
      `translate(-50%,-50%) translate(${im.tx}px,${im.ty}px) scale(${im.scale})`;
    syncRot();
  }

  /* ---------------------------------------------------------- 事件 */
  function setXiang(v) {
    v = ((v % 360) + 360) % 360;
    state.duXiang = v;
    recompute();
  }

  $("duXiang").addEventListener("input", e => {
    const v = parseFloat(e.target.value);
    if (!isNaN(v)) setXiang(v);
  });
  $("duZuo").addEventListener("input", e => {
    const v = parseFloat(e.target.value);
    if (!isNaN(v)) setXiang(v + 180);
  });
  $("duSlider").addEventListener("input", e => setXiang(parseFloat(e.target.value)));

  $("declIn").addEventListener("input", e => {
    const v = parseFloat(e.target.value);
    state.decl = isNaN(v) ? 0 : Math.max(-30, Math.min(30, v));
    recompute();
  });

  $("buildYear").addEventListener("input", e => {
    const y = parseInt(e.target.value, 10);
    if (y >= 1864 && y <= 2100) {
      state.buildYear = y;
      state.buildYun = XK.yunOfYear(y);
      recompute();
    }
  });
  $("buildYun").addEventListener("change", e => {
    state.buildYun = parseInt(e.target.value, 10);
    recompute();
  });
  $("year").addEventListener("input", e => {
    const y = parseInt(e.target.value, 10);
    if (y >= 1900 && y <= 2100) { state.year = y; recompute(); }
  });
  /* 「图上为」：图纸上方对应的实地方位。九宫、罗盘都靠它摆位，
     所以这才是真正意义上的「按房屋朝向自动对齐」——填对度数，图一张都不用转。
     手动旋转只管另一件事：图纸墙线本身画歪了没有。 */
  function setUpDeg(v) {
    v = Math.round(((v % 360) + 360) % 360);
    state.upDir = v;
    $("upDeg").value = v;
    renderGrid(); renderCards();
  }
  $("upDeg").addEventListener("input", e => {
    const v = parseFloat(e.target.value);
    if (!isNaN(v)) setUpDeg(v);
  });
  [["upN", 0], ["upE", 90], ["upS", 180], ["upW", 270]].forEach(([id, d]) => {
    $(id).addEventListener("click", () => setUpDeg(d));
  });
  $("upZuo").addEventListener("click", () => setUpDeg(state.duXiang + 180));
  $("upXiang").addEventListener("click", () => setUpDeg(state.duXiang));

  ["lp", "yun", "shan", "xiang", "year", "color"].forEach(k => {
    const el = $("ly" + k[0].toUpperCase() + k.slice(1));
    el.addEventListener("change", () => { state.layers[k] = el.checked; renderGrid(); });
  });

  // 双滑块联动（面板与工具条）
  function linkPair(a, b, key, fmt, after) {
    const A = $(a), B = $(b);
    const set = v => {
      state.img[key] = v;
      A.value = v; B.value = key === "scale" ? Math.round(v * 100) : v;
      applyImg(); after && after();
    };
    A.addEventListener("input", e => set(key === "scale" ? parseFloat(e.target.value) / 100 : parseFloat(e.target.value)));
    B.addEventListener("input", e => set(key === "scale" ? parseFloat(e.target.value) / 100 : parseFloat(e.target.value)));
    return set;
  }
  linkPair("scale", "toolScale", "scale", null, syncUI);

  /* ---------------------------------------------------------- 图旋转
     逐度微调是主力：滑块 step=1，两边各有 −1°/+1° 可以连点。
     自动摆正靠主墙线方向：把当前（已带转角的）画面缩到 360×360 画布上，
     跑 Sobel 取梯度方向、按 1° 分桶累加强度，峰值就是墙线的主方向。 */
  function applyRot(v) {
    let r = ((v + 180) % 360 + 360) % 360 - 180;     // 归到 -180..180
    r = Math.round(r * 10) / 10;                      // 0.1° 精度，够细又不抖
    state.img.rot = r;
    $("rot").value = Math.round(r);
    $("toolRot").value = Math.round(r);
    applyImg();
    renderGrid();
    syncUI();
  }

  function detectLevel() {
    const iw = imgEl.naturalWidth, ih = imgEl.naturalHeight;
    if (!iw || !ih) return null;
    const N = 480;
    const cv = document.createElement("canvas");
    cv.width = N; cv.height = N;
    const ctx = cv.getContext("2d", { willReadFrequently: true });
    if (!ctx) return null;
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, N, N);
    const k = Math.min(N / iw, N / ih) * 0.66;       // 留够余量，转到 45° 也不出画
    const dw = iw * k, dh = ih * k;
    ctx.save();
    ctx.translate(N / 2, N / 2);
    ctx.rotate((state.img.rot || 0) * Math.PI / 180);
    try { ctx.drawImage(imgEl, -dw / 2, -dh / 2, dw, dh); } catch (err) { return null; }
    ctx.restore();

    let data;
    try { data = ctx.getImageData(0, 0, N, N).data; } catch (err) { return null; }
    const g = new Float32Array(N * N);
    for (let i = 0; i < N * N; i++) {
      g[i] = 0.299 * data[i * 4] + 0.587 * data[i * 4 + 1] + 0.114 * data[i * 4 + 2];
    }
    const hist = new Float64Array(180);
    let sum = 0;
    for (let y = 1; y < N - 1; y++) {
      for (let x = 1; x < N - 1; x++) {
        const i = y * N + x;
        const gx = (g[i - N + 1] + 2 * g[i + 1] + g[i + N + 1]) -
                   (g[i - N - 1] + 2 * g[i - 1] + g[i + N - 1]);
        const gy = (g[i + N - 1] + 2 * g[i + N] + g[i + N + 1]) -
                   (g[i - N - 1] + 2 * g[i - N] + g[i - N + 1]);
        const m = Math.sqrt(gx * gx + gy * gy);
        if (m < 30) continue;                        // 只吃明显的边：墙线、门框
        let a = Math.atan2(gy, gx) * 180 / Math.PI;  // 梯度方向（边的法向）
        a = ((a % 180) + 180) % 180;
        hist[Math.round(a) % 180] += m;
        sum += m;
      }
    }
    if (sum < 1) return null;
    let best = 0, bv = -1;
    for (let k2 = 0; k2 < 180; k2++) {
      const v = hist[(k2 + 179) % 180] * 0.5 + hist[k2] + hist[(k2 + 1) % 180] * 0.5;
      if (v > bv) { bv = v; best = k2; }
    }
    // 峰位只是 1° 一格，直接拿来用会有 ±0.5° 的抖动。
    // 在峰附近 ±4° 里按强度做圆周加权平均（周期 180°，所以用 2θ 求平均），
    // 连续点两次也不会来回漂。
    let sw = 0, sc = 0, ss = 0;
    for (let dk = -4; dk <= 4; dk++) {
      const idx = ((best + dk) % 180 + 180) % 180;
      const w = hist[idx];
      const th = (best + dk) * 2 * Math.PI / 180;
      sw += w; sc += w * Math.cos(th); ss += w * Math.sin(th);
    }
    let peak = best;
    if (sw > 0 && (sc || ss)) {
      let ang = Math.atan2(ss, sc) * 90 / Math.PI;   // 2θ 的一半，回到度数
      ang = ((ang % 180) + 180) % 180;
      peak = ang;
    }
    // 峰位是梯度方向；墙线方向与它差 90°。要归到水平/垂直，取模 90 的余量
    let r = (peak + 90) % 90;
    if (r > 45) r -= 90;
    return { deg: -r, conf: bv / sum };
  }

  function autoLevel() {
    if (!state.img.src) { $("hRot").textContent = "先上传结构图。"; return; }
    const d = detectLevel();
    if (!d) { $("hRot").textContent = "读不出图里的直线（可能是照片太糊或全是弧线）。用 −1°／+1° 手动转。"; return; }
    if (Math.abs(d.deg) < 0.5) {
      $("hRot").textContent = `墙线已经是正的（偏差 ${Math.abs(d.deg).toFixed(1)}° 以内），没有改动。`;
      return;
    }
    applyRot(state.img.rot + d.deg);
    $("hRot").textContent =
      `墙线原偏 ${Math.abs(d.deg).toFixed(1)}°，已转 ${d.deg > 0 ? "+" : ""}${d.deg.toFixed(1)}°，` +
      `当前 ${state.img.rot}°。不对就按 −1°／+1° 微调。`;
  }

  ["rot", "toolRot"].forEach(id => $(id).addEventListener("input", e => {
    applyRot(parseFloat(e.target.value));
  }));
  [["rotM", -1], ["rotM2", -1], ["rotP", 1], ["rotP2", 1]].forEach(([id, d]) => {
    $(id).addEventListener("click", () => applyRot(state.img.rot + d));
  });
  ["rotZ", "rotZ2"].forEach(id => $(id).addEventListener("click", () => applyRot(0)));
  ["rotAuto", "rotAuto2"].forEach(id => $(id).addEventListener("click", autoLevel));

  /* 舞台内的转图条：与顶栏／面板那两套共用 applyRot，
     三处永远同值。它是主入口——转图时眼睛不该离开房子。 */
  $("rotBarM").addEventListener("click", () => applyRot(state.img.rot - 1));
  $("rotBarP").addEventListener("click", () => applyRot(state.img.rot + 1));
  $("rotBarAuto").addEventListener("click", autoLevel);
  $("rotBarS").addEventListener("input", e => applyRot(parseFloat(e.target.value)));
  // 收起后胶囊上仍写着当前转角：不展开也知道自己转到哪了
  function syncRotBarLabel(rv) {
    const t = $("rotBarToggle");
    if (!t) return;
    const col = $("rotBar").classList.contains("collapsed");
    const v = rv != null ? rv : (state.img.rot > 0 ? "+" : "") + state.img.rot + "°";
    t.textContent = col ? "转图 " + v : "收起";
    t.title = col ? "展开转图条" : "收起转图条";
  }
  $("rotBarToggle").addEventListener("click", () => {
    $("rotBar").classList.toggle("collapsed");
    syncRotBarLabel();
    placeRotBar();        // 宽度从 246 缩到 58，夹取位置得重算
  });
  // 有图时按 ← → 微调 1°，Shift 一步 5°——比拖着滑块对墙线准得多
  document.addEventListener("keydown", e => {
    if (!state.img.src) return;
    const t = e.target;
    if (t && (/^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName) || t.isContentEditable)) return;
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const step = (e.shiftKey ? 5 : 1) * (e.key === "ArrowLeft" ? -1 : 1);
    applyRot(state.img.rot + step);
  });

  $("panFade").addEventListener("input", e => {
    state.panFade = parseFloat(e.target.value) / 100;
    applyPanFade();
  });
  $("opac").addEventListener("input", e => {
    state.img.opac = parseFloat(e.target.value) / 100;
    applyImg();
  });

  /* ---------------------------------------------------------- 上传结构图
     三个入口共用一条通路：面板按钮 / 顶栏按钮 / 舞台中央卡片，
     另外支持把图片拖进舞台、以及 Ctrl+V 粘贴截图。 */
  function loadPlanFile(f) {
    if (!f || !(f.type || "").startsWith("image/")) return false;
    presetWall = null;             // 换成人家的图了，之前那张图的墙框作废
    state.imgLocked = true;
    const rd = new FileReader();
    rd.onload = ev => {
      state.img.src = ev.target.result;
      state.img.tx = 0; state.img.ty = 0;
      // 必须先绑 onload 再设 src：缓存命中的图片会同步触发 load，
      // 反过来写会漏掉回调，图就停在未缩放状态
      imgEl.onload = () => whenStageReady(S0 => {
        const iw = imgEl.naturalWidth, ih = imgEl.naturalHeight;
        fitRectToImage(iw, ih, S0);
        const k = Math.max(state.rect.w * S0.width / iw, state.rect.h * S0.height / ih);
        state.img.scale = k;
        $("scale").value = Math.round(k * 100);
        $("toolScale").value = Math.round(k * 100);
        applyImg(); syncUI(); renderGrid(); updateUpLabel();
      });
      imgEl.src = ev.target.result;
      syncPlanUI();
    };
    rd.readAsDataURL(f);
    return true;
  }

  function updateUpLabel() {
    const has = !!state.img.src;
    $("btnUp2").textContent = has ? "换图" : "上传图";
    $("btnUp").textContent = has ? "换一张结构图" : "上传户型图 / 结构图";
  }

  /* 没载图时把「图旋转 / 缩放」藏掉——它们只作用于图片，
     放在空舞台上只会让人以为能转九宫。九宫本身与图片无关，照样满屏看。 */
  function syncPlanUI() {
    const has = !!state.img.src;
    $("grpRot").style.display = has ? "" : "none";
    $("grpScale").style.display = has ? "" : "none";
    // 转图条只在有图时出现：没图时它没有任何作用对象
    $("rotBar").hidden = !has;
    stage.classList.toggle("hasImg", has);
    applyPanFade();          // 有图才淡化；换图／去图都要重算
    updateUpLabel();
    renderGrid();
  }

  const pickFile = () => $("file").click();
  ["btnUp", "btnUp2"].forEach(id => $(id).addEventListener("click", pickFile));
  $("file").addEventListener("change", e => {
    const ok = loadPlanFile(e.target.files[0]);
    e.target.value = "";            // 同一个文件连选两次也要能触发
    if (!ok) return;
  });

  // 拖图片文件进舞台
  stage.addEventListener("dragover", e => {
    e.preventDefault();
    const it = e.dataTransfer && e.dataTransfer.items;
    if (!it || !it.length || Array.prototype.some.call(it,
        x => x.kind === "file" && (!x.type || x.type.startsWith("image/")))) {
      stage.classList.add("drop");
    }
  });
  stage.addEventListener("dragleave", e => {
    if (e.target === stage || !stage.contains(e.relatedTarget)) stage.classList.remove("drop");
  });
  stage.addEventListener("drop", e => {
    e.preventDefault(); stage.classList.remove("drop");
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    loadPlanFile(f);
  });

  // Ctrl+V 粘贴截图
  document.addEventListener("paste", e => {
    const items = (e.clipboardData && e.clipboardData.items) || [];
    for (let i = 0; i < items.length; i++) {
      if (items[i].type && items[i].type.startsWith("image/")) {
        const f = items[i].getAsFile();
        if (f && loadPlanFile(f)) { e.preventDefault(); return; }
      }
    }
  });

  $("btnReset").addEventListener("click", () => {
    state.img.tx = 0; state.img.ty = 0; state.img.rot = 0;
    state.img.opac = 1;
    $("rot").value = 0; $("toolRot").value = 0;
    $("opac").value = 100;
    state.rect = { x: 0.22, y: 0.16, w: 0.56, h: 0.66 };
    applyImg(); renderGrid(); syncUI();
  });

  const doPrint = () => window.print();
  $("btnPrint").addEventListener("click", doPrint);
  $("btnPrint2").addEventListener("click", doPrint);

  // 换替卦模式＝换一套起盘口径，整盘重排
  $("tiMode").addEventListener("change", e => {
    state.tiMode = e.target.value;
    recompute();
  });

  // 测量方式不改变盘面，只改「这个度数能不能信」的说明与报告字段
  $("measure").addEventListener("change", e => {
    state.measure = e.target.value;
    syncUI();
  });

  // 窄屏：参数面板浮层
  $("btnPanel").addEventListener("click", () => $("panel").classList.add("open"));
  $("btnClose").addEventListener("click", () => $("panel").classList.remove("open"));

  /* ---------------------------------------------------------- 拖拽 */
  let drag = null;
  let presetWall = null;   // 预置底图的外墙归一化框（INIT.rect）

  stage.addEventListener("pointerdown", e => {
    // 浮条是控件，不是画布：点到它不能当成「拖图」
    if (e.target.closest && e.target.closest(".rotBar")) return;
    if (e.target.classList.contains("hd")) {
      drag = { mode: "handle", h: e.target.dataset.h,
               cx0: e.clientX, cy0: e.clientY, r0: { ...state.rect } };
    } else if (e.target === rectEl || e.target.parentNode === rectEl) {
      drag = { mode: "rect", cx0: e.clientX, cy0: e.clientY, r0: { ...state.rect } };
    } else {
      drag = { mode: "img", cx: e.clientX, cy: e.clientY,
               tx0: state.img.tx, ty0: state.img.ty };
      stage.classList.add("dragging");
    }
    stage.setPointerCapture(e.pointerId);
    e.preventDefault();
  });

  stage.addEventListener("pointermove", e => {
    if (!drag) return;
    const S = stage.getBoundingClientRect();

    if (drag.mode === "img") {
      // 图跟着手指走：屏幕位移要换回图自己的坐标系（图转过就不同向）
      const [mx, my] = unrot(e.clientX - drag.cx, e.clientY - drag.cy, state.img.rot || 0);
      state.img.tx = drag.tx0 + mx;
      state.img.ty = drag.ty0 + my;
      state.imgLocked = true;      // 动过手就别再被自动贴合拉回去
      applyImg();
      return;
    }
    // 外墙框不旋转，所以屏幕位移就是框的位移，不用换算
    const dx = (e.clientX - drag.cx0) / S.width;
    const dy = (e.clientY - drag.cy0) / S.height;
    const r0 = drag.r0;
    const MIN = 0.08;
    state.imgLocked = true;        // 手动调过框，就不再用预置的贴合结果覆盖

    if (drag.mode === "rect") {
      state.rect.x = Math.min(Math.max(0, r0.x + dx), 1 - r0.w);
      state.rect.y = Math.min(Math.max(0, r0.y + dy), 1 - r0.h);
    } else {
      let { x, y, w, h } = r0;
      if (drag.h.includes("w")) { const nx = Math.min(r0.x + dx, r0.x + r0.w - MIN); w = r0.w + (r0.x - nx); x = nx; }
      if (drag.h.includes("e")) { w = Math.max(MIN, r0.w + dx); }
      if (drag.h.includes("n")) { const ny = Math.min(r0.y + dy, r0.y + r0.h - MIN); h = r0.h + (r0.y - ny); y = ny; }
      if (drag.h.includes("s")) { h = Math.max(MIN, r0.h + dy); }
      x = Math.max(0, x); y = Math.max(0, y);
      w = Math.min(w, 1 - x); h = Math.min(h, 1 - y);
      state.rect = { x, y, w, h };
    }
    renderGrid();
  });

  const endDrag = () => { drag = null; stage.classList.remove("dragging"); };
  stage.addEventListener("pointerup", endDrag);
  stage.addEventListener("pointercancel", endDrag);

  // 滚轮缩放（桌面）
  stage.addEventListener("wheel", e => {
    if (!state.img.src) return;
    e.preventDefault();
    const k = Math.exp(-e.deltaY * 0.0012);
    state.img.scale = Math.max(0.2, Math.min(4, state.img.scale * k));
    $("scale").value = Math.round(state.img.scale * 100);
    $("toolScale").value = Math.round(state.img.scale * 100);
    applyImg(); syncUI();
  }, { passive: false });

  // 舞台尺寸一变（面板开合、上下两条横条显隐、手机旋转）就得重画，
  // 否则九宫会按旧尺寸算百分比，贴边或被裁
  if (window.ResizeObserver) {
    let lw = 0, lh = 0;
    new ResizeObserver(es => {
      const b = es[0].contentRect;
      if (Math.abs(b.width - lw) < 1 && Math.abs(b.height - lh) < 1) return;
      lw = b.width; lh = b.height;
      renderGrid();
    }).observe(stage);
  }

  let rzT = null;
  window.addEventListener("resize", () => {
    renderGrid();
    clearTimeout(rzT);
    rzT = setTimeout(() => {
      if (!state.img.src) return;
      // 只在框明显退化（宽或高过小）时重算，免得冲掉用户手动拖好的框
      if (state.rect.w < 0.12 || state.rect.h < 0.12) {
        const iw = imgEl.naturalWidth, ih = imgEl.naturalHeight;
        if (fitRectToImage(iw, ih)) {
          state.img.scale = Math.max(state.rect.w * stage.clientWidth / iw,
                                     state.rect.h * stage.clientHeight / ih);
          applyImg(); renderGrid();
        }
      }
    }, 180);
  });

  /* ---------------------------------------------------------- 示例户型 */
  function demoPlan() {
    // 生成一张示意户型（不是真实图纸，只为演示叠加方式）
    const w = 560, h = 660, P = 3;
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
      <rect width="${w}" height="${h}" fill="#ffffff"/>
      <g stroke="#3a3630" stroke-width="4" fill="none">
        <rect x="${P}" y="${P}" width="${w - P * 2}" height="${h - P * 2}"/>
        <line x1="${P}" y1="250" x2="330" y2="250"/>
        <line x1="330" y1="${P}" x2="330" y2="460"/>
        <line x1="330" y1="460" x2="${w - P}" y2="460"/>
        <line x1="${P}" y1="460" x2="330" y2="460"/>
        <line x1="185" y1="460" x2="185" y2="${h - P}"/>
      </g>
      <g font-family="sans-serif" font-size="17" fill="#5a544a" text-anchor="middle">
        <text x="165" y="150">主卧</text>
        <text x="445" y="150">次卧</text>
        <text x="445" y="350">厨房</text>
        <text x="165" y="360">客厅</text>
        <text x="95" y="570">卫生间</text>
        <text x="258" y="570">阳台</text>
        <text x="445" y="570">入户</text>
      </g>
      <g stroke="#8a8378" stroke-width="6" stroke-linecap="round">
        <line x1="300" y1="600" x2="370" y2="600"/>
      </g>
    </svg>`;
    const url = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    state.img.src = url;
    imgEl.onload = () => whenStageReady(S0 => {
      fitRectToImage(w, h, S0);
      const k = Math.max(state.rect.w * S0.width / w, state.rect.h * S0.height / h);
      state.img.scale = k;
      state.img.tx = 0; state.img.ty = 0; state.img.rot = 0;
      $("rot").value = 0; $("toolRot").value = 0;
      $("scale").value = Math.round(k * 100);
      $("toolScale").value = Math.round(k * 100);
      applyImg(); syncUI(); renderGrid(); updateUpLabel();
    });
    imgEl.src = url;
    syncPlanUI();
  }
  $("btnDemo").addEventListener("click", demoPlan);

  /* ---------------------------------------------------------- 预置底图
     给某一个宅子出文件时，可以把户型图直接焊进页面：打开就是「自家图＋盘」，
     省掉「先找文件、再上传」这一步，也免得图传到一半被微信压掉。
     INIT.rect 是外墙在图上的归一化位置（x,y,w,h）。有它就能把图缩放到
     「墙框正好压住九宫框」——尺寸标注自然落到框外，第一眼就是贴合状态，
     不用先拖半天框。没有它就退回「整张图塞进框」。 */
  /* 三方对齐的三个数必须用同一份舞台尺寸算：
     先按墙框宽高比定框，再按框宽反推缩放，最后把墙框中心平移到框中心。
     任意两步用不同尺寸（比如框用旧高度、缩放用新高度）就会差出几十像素，
     表现出来就是「图比框高一截、尺寸标注泡在格子里」。 */
  function alignPreset(S) {
    const wall = presetWall;
    const iw = imgEl.naturalWidth, ih = imgEl.naturalHeight;
    if (!wall || !iw || !ih || !S || S.width < 80 || S.height < 80) return false;
    const W = S.width, H = S.height;
    const ratio = wall.w * iw / (wall.h * ih);
    let rw = 0.62, rh = rw * (W / H) / ratio;
    if (rh > 0.86) { rh = 0.86; rw = rh * ratio * H / W; }
    if (rw > 0.88) { rw = 0.88; rh = rw * (W / H) / ratio; }
    const x = (1 - rw) / 2, y = (1 - rh) / 2;
    state.rect = { x, y, w: rw, h: rh };
    const k = rw * W / (wall.w * iw);
    state.img.scale = k;
    state.img.tx = x * W + rw * W / 2 - W / 2 - (wall.x + wall.w / 2 - 0.5) * iw * k;
    state.img.ty = y * H + rh * H / 2 - H / 2 - (wall.y + wall.h / 2 - 0.5) * ih * k;
    $("scale").value = Math.round(k * 100);
    $("toolScale").value = Math.round(k * 100);
    return true;
  }

  function presetPlan() {
    if (!INIT.img) return;
    presetWall = (INIT.rect && INIT.rect.w > 0 && INIT.rect.h > 0) ? INIT.rect : null;
    state.img.src = INIT.img;
    if (INIT.opac != null) state.img.opac = INIT.opac;
    if (INIT.panFade != null) state.panFade = INIT.panFade;
    imgEl.onload = () => whenStageReady(() => {
      const S = stage.getBoundingClientRect();
      state.img.rot = INIT.imgRot || 0;
      $("rot").value = state.img.rot; $("toolRot").value = state.img.rot;
      if (!alignPreset(S)) {
        const iw = imgEl.naturalWidth, ih = imgEl.naturalHeight;
        fitRectToImage(iw, ih, S);
        state.img.scale = Math.max(state.rect.w * S.width / iw, state.rect.h * S.height / ih);
        state.img.tx = 0; state.img.ty = 0;
        $("scale").value = Math.round(state.img.scale * 100);
        $("toolScale").value = Math.round(state.img.scale * 100);
      }
      applyImg(); syncUI(); syncPlanUI(); renderGrid(); updateUpLabel();
    });
    imgEl.src = INIT.img;
  }

  /* ---------------------------------------------------------- 启动 */
  recompute();
  applyImg();
  applyPanFade();
  // 手机屏幕本来就窄，浮条展开会吃掉小半个舞台；先收成胶囊，需要时再点开
  if (window.matchMedia && window.matchMedia("(max-width:720px)").matches) {
    $("rotBar").classList.add("collapsed");
    syncRotBarLabel();
  }
  syncPlanUI();
  renderGrid();
  if (INIT.img) setTimeout(presetPlan, 60);
  else if (INIT.demo || /[?&]demo=1/.test(location.search)) setTimeout(demoPlan, 60);
  window.addEventListener("load", () => { renderGrid(); });
})();
