# -*- coding: utf-8 -*-
"""元堂游年节律图（SVG）
只画「当年所变之爻」的推进，不画旺衰数值。
纵轴是爻位（初一→上六），不是吉凶分。理由见 qiyun.py 文件头。
折返段画虚线并标「复自下起」——那是回到初位的循环，不是下跌。
"""
W = 680
POSNAME = ['初', '二', '三', '四', '五', '上']

# 兼行层上带高度（无兼行层时为 0，SVG 仍为 400）
JX_TOP = 0
JX_BOT = 118


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _render_jianxing(A, r, jx):
    """兼行层上带：卷六「起大运」，学兼而行之者备，非河洛本法。
    横轴＝大运序，点旁标格码；命中实心、落空空心并标邻格。
    与下带（元堂一轮）不合并——两者是不同的数，不可互证。"""
    items = jx['items']
    m = len(items)
    x0, x1 = 96, 486
    step = (x1 - x0) / max(m - 1, 1)
    base_y = 64
    A('<text x="40" y="20" font-size="13" font-weight="600" fill="#4a4a8a">'
      '兼行层 · 卷六起大运（非河洛本法）</text>')
    A(f'<text x="40" y="38" font-size="11" fill="#888">'
      f'起数 {jx["base"]}，{jx["bu"]}部；格码＝起数＋「运支顺数至日支」位数（含首尾）。'
      f'与下带分属两套数，不合并、不互证</text>')
    # 分隔线与标题
    A(f'<line x1="40" y1="{JX_BOT - 2}" x2="{W - 40}" y2="{JX_BOT - 2}" '
      f'stroke="#d9d9e8" stroke-width="1"/>')
    for k, it in enumerate(items):
        x = x0 + k * step
        hit = it['命中'] is True
        empty = it['命中'] is None
        code = it.get('格码')
        yun = it.get('运', '')
        if hit:
            A(f'<circle cx="{x:.1f}" cy="{base_y}" r="5" fill="#4a4a8a"/>')
            A(f'<text x="{x:.1f}" y="{base_y + 22}" font-size="11" fill="#4a4a8a" '
              f'text-anchor="middle">{code}</text>')
            A(f'<text x="{x:.1f}" y="{base_y + 38}" font-size="10" fill="#666" '
              f'text-anchor="middle">{it["部"]}部 p{it["页"]}</text>')
        elif empty:
            A(f'<circle cx="{x:.1f}" cy="{base_y}" r="5" fill="#ffffff" '
              f'stroke="#c0c0c0" stroke-width="1.5" stroke-dasharray="2 2"/>')
            A(f'<text x="{x:.1f}" y="{base_y + 22}" font-size="11" fill="#999" '
              f'text-anchor="middle">{code}</text>')
            A(f'<text x="{x:.1f}" y="{base_y + 38}" font-size="9.5" fill="#b0b0b0" '
              f'text-anchor="middle">落空</text>')
        else:
            A(f'<circle cx="{x:.1f}" cy="{base_y}" r="5" fill="#ffffff" '
              f'stroke="#e0e0e0" stroke-width="1"/>')
        A(f'<text x="{x:.1f}" y="{base_y - 14}" font-size="11" fill="#1a1a1a" '
          f'text-anchor="middle">{_esc(yun)}</text>')


def render(r, path):
    if not r.get('ok'):
        raise SystemExit('无数据：' + r.get('reason', ''))
    steps = r['steps']
    n = len(steps)
    span = r['span']
    j = r['yuandang'] - 1
    is_yang = r['yuandang_yinyang'] == '阳爻'
    jx = r.get('jianxing')
    has_jx = bool(jx and jx.get('ok') and jx.get('items'))
    H = 400 + (JX_BOT - JX_TOP if has_jx else 0)

    # 下带（元堂一轮）区域的纵坐标，随是否有兼行层下移
    off = JX_BOT - JX_TOP if has_jx else 0
    top, bot = 136 + off, 288 + off
    yh = (bot - top) / 5.0
    x0, x1 = 96, 486
    step = (x1 - x0) / max(n - 1, 1)

    def px(k):
        return x0 + k * step

    def py(pos):
        return bot - (pos - 1) * yh

    out = []
    A = out.append
    A(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" '
      f'font-family="Microsoft YaHei,PingFang SC,Noto Sans SC,sans-serif">')
    A(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')

    # ===== 兼行层上带（卷六起大运，非本法） =====
    if has_jx:
        _render_jianxing(A, r, jx)

    A('<text x="40" y="32" font-size="15" font-weight="600" fill="#1a1a1a"'
      f' transform="translate(0 {off})">元堂游年 · 逐年所变之爻</text>')
    A(f'<text x="40" y="54" font-size="12" fill="#666" transform="translate(0 {off})">'
      f'{_esc(r["bazi"])}　{r["sex"]}命　生时{_esc(r["hour"] or "未详")}　'
      f'天{r["tian"]}／地{r["di"]}</text>')
    A(f'<text x="40" y="74" font-size="12" fill="#666" transform="translate(0 {off})">'
      f'先天卦 {_esc(r["xiantian"])}　元堂 {_esc(r["yuandang_name"])}'
      f'（{r["yuandang_yinyang"]}，一轮 {span} 年）　'
      f'后天卦 {_esc(r["houtian"])} {_esc(r["houtian_yao"] or "")}</text>')
    A(f'<text x="40" y="104" font-size="11" fill="#8a8a8a" transform="translate(0 {off})">'
      f'纵轴＝当年所变之爻的爻位，非吉凶分值；虚线折返为回到初位，不是下跌</text>')

    for i in range(6):
        y = py(i + 1)
        A(f'<line x1="{x0 - 16}" y1="{y:.1f}" x2="{x1 + 12}" y2="{y:.1f}" '
          f'stroke="#ececec" stroke-width="0.7"/>')
        A(f'<text x="{x0 - 24}" y="{y + 4:.1f}" font-size="11" fill="#8a8a8a" '
          f'text-anchor="end">{POSNAME[i]}</text>')

    yb = (py(3) + py(4)) / 2
    A(f'<line x1="{x0 - 16}" y1="{yb:.1f}" x2="{x1 + 12}" y2="{yb:.1f}" '
      f'stroke="#c9c9c9" stroke-width="1" stroke-dasharray="5 4"/>')
    A(f'<text x="{x1 + 16}" y="{yb - 5:.1f}" font-size="10" fill="#9a9a9a">内卦</text>')
    A(f'<text x="{x1 + 16}" y="{yb + 10:.1f}" font-size="10" fill="#9a9a9a">外卦</text>')
    xs, ys, poss = [], [], []
    for k, s in enumerate(steps):
        pos = s['变爻位'] if s['变爻位'] else j + 1
        xs.append(px(k)); ys.append(py(pos)); poss.append(pos)

    for k in range(n - 1):
        down = poss[k + 1] < poss[k]
        dash = ' stroke-dasharray="4 4" opacity="0.75"' if down else ''
        A(f'<line x1="{xs[k]:.1f}" y1="{ys[k]:.1f}" x2="{xs[k + 1]:.1f}" '
          f'y2="{ys[k + 1]:.1f}" stroke="#b5762a" stroke-width="2" '
          f'stroke-linecap="round"{dash}/>')
        if down:
            mx = (xs[k] + xs[k + 1]) / 2
            my = (ys[k] + ys[k + 1]) / 2
            if poss[k + 1] == 1 and poss[k] == 6:
                lab = '复自下起'
            elif poss[k + 1] == j + 1:
                lab = '复取应爻'
            else:
                lab = ''
            if lab:
                tw = len(lab) * 10 + 6
                A(f'<rect x="{mx + 4:.1f}" y="{my - 9:.1f}" width="{tw}" height="13" '
                  f'fill="#ffffff"/>')
                A(f'<text x="{mx + 7:.1f}" y="{my + 1:.1f}" font-size="10" fill="#b5762a">'
                  f'{lab}</text>')

    for k, (s, x, y) in enumerate(zip(steps, xs, ys)):
        A(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#ffffff" '
          f'stroke="#b5762a" stroke-width="2"/>')
        A(f'<text x="{x:.1f}" y="{bot + 26}" font-size="13" fill="#1a1a1a" '
          f'text-anchor="middle">{_esc(s["卦"])}</text>')
        tag = '守元堂' if s['首年不变'] else '变' + s['变爻名']
        note = ''
        if is_yang and s['岁'] in (2, 3):
            note = '·应'
        A(f'<text x="{x:.1f}" y="{bot + 43}" font-size="10.5" fill="#9a9a9a" '
          f'text-anchor="middle">{_esc(tag)}{note}</text>')
        A(f'<text x="{x:.1f}" y="{bot + 60}" font-size="11" fill="#8a8a8a" '
          f'text-anchor="middle">{s["岁"]}岁</text>')

    sx = 526
    A(f'<rect x="{sx}" y="{top - 16}" width="{W - 44 - sx}" '
      f'height="{bot - top + 22}" fill="#f5f5f5"/>')
    A(f'<text x="{sx + 12}" y="{top + 2}" font-size="11" fill="#a0a0a0">原文只给一轮</text>')
    A(f'<text x="{sx + 12}" y="{top + 19}" font-size="11" fill="#a0a0a0">此处不续推</text>')

    A(f'<text x="40" y="{H - 16}" font-size="11" fill="#8a8a8a">'
      f'※ 原书岁运只列元堂一轮（阳爻九年／阴爻六年），走完即止，未给第二轮接续之法。'
      f'故本图止于 {span} 岁。</text>')
    A('</svg>')

    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
    return path
