// ────────────────────────────────────────────────────────────
// 气运节奏图（元堂游年一轮）—— 河洛本法，只画一轮，不画长轴
// 数据逻辑与 scripts/qiyun.py 的 flip_idx_seq + chain 严格一致。
// 返回一个 report 卡片 HTML（含内联 SVG），纵轴＝当年所变之爻的爻位，非吉凶分。
// ────────────────────────────────────────────────────────────
function hlQiyunCurve(r) {
  if (!r || !r.ok || r.lines == null || r.yuandang == null) {
    return '<div class="rep"><h1>气运节奏图</h1><div class="warn">请先起盘并定元堂（需生时）。</div></div>';
  }
  const lines = r.lines;                 // 6 个 0/1，自下而上
  const j = r.yuandang - 1;              // 元堂爻 0 起下标
  const isYang = lines[j] === 1;
  const POS = ['初', '二', '三', '四', '五', '上'];

  function yaoLabel(ls, i) {
    const yy = ls[i] === 1 ? '九' : '六';
    if (i === 0) return '初' + yy;
    if (i === 5) return '上' + yy;
    return yy + POS[i];
  }
  // 逐年所变爻位（0 起；首年不变记 null）
  function flipSeq() {
    if (!isYang) { const a = []; for (let k = 0; k < 6; k++) a.push((j + k) % 6); return a; }
    // 阳爻阳年版
    return [null, (j + 3) % 6, j % 6, (j + 1) % 6, (j + 2) % 6, (j + 3) % 6, (j + 4) % 6, (j + 5) % 6, j % 6];
  }
  const idxs = flipSeq();
  let cur = lines.slice();
  const steps = [];
  for (let k = 0; k < idxs.length; k++) {
    const ix = idxs[k];
    if (ix != null) cur[ix] = 1 - cur[ix];
    steps.push({
      age: k + 1,
      gua: HL_LINES_GUA[cur.join(',')],
      pos: ix != null ? ix + 1 : j + 1,
      yaoName: ix != null ? yaoLabel(lines, ix) : '守元堂',
      firstUnchanged: ix == null,
    });
  }
  const span = isYang ? 9 : 6;
  const yuanName = r.yuandang_name || yaoLabel(lines, j);

  // —— SVG 渲染（下带，无兼行层）——
  const W = 680, H = 400, x0 = 96, x1 = 486, top = 136, bot = 288;
  const yh = (bot - top) / 5.0, step = (x1 - x0) / Math.max(steps.length - 1, 1);
  const px = k => x0 + k * step;
  const py = pos => bot - (pos - 1) * yh;
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 400" style="width:100%;height:auto;max-width:680px;display:block;margin:8px auto">';
  svg += '<rect width="680" height="400" fill="#ffffff"/>';
  svg += '<text x="40" y="32" font-size="15" font-weight="600" fill="#1a1a1a" font-family="inherit">元堂游年 · 逐年所变之爻</text>';
  svg += '<text x="40" y="54" font-size="12" fill="#666" font-family="inherit">' + esc(r.bazi || '') + '　' + esc(r.sex || '') + '命　先天卦 ' + esc(r.gua || '') + '　元堂 ' + esc(yuanName) + '（' + (isYang ? '阳爻' : '阴爻') + '，一轮 ' + span + ' 年）</text>';
  svg += '<text x="40" y="74" font-size="12" fill="#666" font-family="inherit">' + (r.houtiang && r.houtiang.gua ? '后天卦 ' + esc(r.houtiang.gua) : '') + '</text>';
  svg += '<text x="40" y="104" font-size="11" fill="#8a8a8a" font-family="inherit">纵轴＝当年所变之爻的爻位，非吉凶分值；虚线折返为回到初位，不是下跌</text>';
  for (let i = 0; i < 6; i++) {
    const y = py(i + 1);
    svg += '<line x1="' + (x0 - 16) + '" y1="' + y.toFixed(1) + '" x2="' + (x1 + 12) + '" y2="' + y.toFixed(1) + '" stroke="#ececec" stroke-width="0.7"/>';
    svg += '<text x="' + (x0 - 24) + '" y="' + (y + 4).toFixed(1) + '" font-size="11" fill="#8a8a8a" text-anchor="end" font-family="inherit">' + POS[i] + '</text>';
  }
  const yb = (py(3) + py(4)) / 2;
  svg += '<line x1="' + (x0 - 16) + '" y1="' + yb.toFixed(1) + '" x2="' + (x1 + 12) + '" y2="' + yb.toFixed(1) + '" stroke="#c9c9c9" stroke-width="1" stroke-dasharray="5 4"/>';
  svg += '<text x="' + (x1 + 16) + '" y="' + (yb - 5).toFixed(1) + '" font-size="10" fill="#9a9a9a" font-family="inherit">内卦</text>';
  svg += '<text x="' + (x1 + 16) + '" y="' + (yb + 10).toFixed(1) + '" font-size="10" fill="#9a9a9a" font-family="inherit">外卦</text>';
  const xs = [], ys = [], poss = [];
  for (let k = 0; k < steps.length; k++) {
    xs.push(px(k)); ys.push(py(steps[k].pos)); poss.push(steps[k].pos);
  }
  for (let k = 0; k < steps.length - 1; k++) {
    const down = poss[k + 1] < poss[k];
    const dash = down ? ' stroke-dasharray="4 4" opacity="0.75"' : '';
    svg += '<line x1="' + xs[k].toFixed(1) + '" y1="' + ys[k].toFixed(1) + '" x2="' + xs[k + 1].toFixed(1) + '" y2="' + ys[k + 1].toFixed(1) + '" stroke="#b5762a" stroke-width="2" stroke-linecap="round"' + dash + '/>';
    if (down) {
      const mx = (xs[k] + xs[k + 1]) / 2, my = (ys[k] + ys[k + 1]) / 2;
      let lab = '';
      if (poss[k + 1] === 1 && poss[k] === 6) lab = '复自下起';
      else if (poss[k + 1] === j + 1) lab = '复取应爻';
      if (lab) {
        const tw = lab.length * 10 + 6;
        svg += '<rect x="' + (mx + 4).toFixed(1) + '" y="' + (my - 9).toFixed(1) + '" width="' + tw + '" height="13" fill="#ffffff"/>';
        svg += '<text x="' + (mx + 7).toFixed(1) + '" y="' + (my + 1).toFixed(1) + '" font-size="10" fill="#b5762a" font-family="inherit">' + lab + '</text>';
      }
    }
  }
  for (let k = 0; k < steps.length; k++) {
    const s = steps[k], x = xs[k], y = ys[k];
    svg += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="4" fill="#ffffff" stroke="#b5762a" stroke-width="2"/>';
    svg += '<text x="' + x.toFixed(1) + '" y="' + (bot + 26) + '" font-size="13" fill="#1a1a1a" text-anchor="middle" font-family="inherit">' + esc(s.gua) + '</text>';
    let tag = s.firstUnchanged ? '守元堂' : '变' + s.yaoName;
    let note = '';
    if (isYang && (s.age === 2 || s.age === 3)) note = '·应';
    svg += '<text x="' + x.toFixed(1) + '" y="' + (bot + 43) + '" font-size="10.5" fill="#9a9a9a" text-anchor="middle" font-family="inherit">' + esc(tag) + note + '</text>';
    svg += '<text x="' + x.toFixed(1) + '" y="' + (bot + 60) + '" font-size="11" fill="#8a8a8a" text-anchor="middle" font-family="inherit">' + s.age + '岁</text>';
  }
  svg += '<rect x="526" y="' + (top - 16) + '" width="110" height="' + (bot - top + 22) + '" fill="#f5f5f5"/>';
  svg += '<text x="538" y="' + (top + 2) + '" font-size="11" fill="#a0a0a0" font-family="inherit">原文只给一轮</text>';
  svg += '<text x="538" y="' + (top + 19) + '" font-size="11" fill="#a0a0a0" font-family="inherit">此处不续推</text>';
  svg += '<text x="40" y="384" font-size="11" fill="#8a8a8a" font-family="inherit">※ 原书岁运只列元堂一轮（阳爻九年／阴爻六年），走完即止，未给第二轮接续之法，故本图止于 ' + span + ' 岁。</text>';
  svg += '</svg>';

  const chain = steps.map(s => s.gua).join(' → ');
  let h = '<div class="rep"><h1>气运节奏图</h1>';
  h += '<div class="tiny" style="text-align:center">元堂 ' + esc(yuanName) + '（' + (isYang ? '阳爻' : '阴爻') + '，管 ' + span + ' 年）　游年：' + esc(chain) + '</div>';
  if (isYang) h += '<div class="tiny" style="color:#8a5a12">阳爻九年分阳年／阴年两版，此图取阳年版（首年守元堂，二岁、三岁取应爻）。</div>';
  h += svg;
  h += '</div>';
  return h;
}
