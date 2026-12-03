# -*- coding: utf-8 -*-
"""河洛理数·气运节律（元堂游年一轮）
配 qiyun_canvas.py 出图；本文件只产数据，不产结论。

口径（重要，勿改）：
  1. 本图只画「元堂爻一轮」游年，即阳爻九年 / 阴爻六年。
     原文（《河洛真数》起例卷下）只列这一轮，未给第二轮接续之法。
     故一切「一生逐年曲线」皆超出本库依据，本脚本不出。
  2. 逐年「变哪一爻」为纯机械规则，可复算：
       阴爻：自本爻起，挨次变去，自下而上，不取应，不分阴阳年。
       阳爻：一岁不变（阳年）／变本爻（阴年）；二岁取应爻；三岁复取应爻；
             四岁起自下而上挨次变去，共六位。
  3. 吉凶档（大吉／半／凶）原文只有三档合成分法，无连续数值。
     本脚本**不预填档位**，只留空位待参评或命例回填。
     理由：预填即自造判据。
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import panqi
import liunian
import ge
import canjian

POS = ['初', '二', '三', '四', '五', '上']


def jianxing(bazi, dayun_list, rows=None):
    """兼行层（卷六「起大运」，学兼而行之者备，非河洛本法）。

    取数（原文，见 06 §8）：大运格码 ＝ 起数 ＋「大运支顺数至日支」位数（含首尾，不乘百）。
    起数＝canjian.qishu(日支, 时支, 年干支)['total']。
    部由年纳音定（qishu 已定）。查格限本部；跨部同码另有其格，不可混取。

    参数：
      bazi        四柱干支序列 [年, 月, 日, 时]
      dayun_list  大运干支序列，如 ['丁巳','戊午',...]
      rows        ge.load() 的格表（可复用以省 IO）

    返回 dict：
      base        起数（整数）
      bu          部（水/火/木/金/土）
      items       [{运, 运支, 步数, 格码, 命中, 部, 页, 男, 女, 岁}]
      命中         命中格条时 True；落空 None（邻格已并入）
    """
    if len(bazi) != 4:
        return {'ok': False, 'reason': '四柱不全，无法起数'}
    year_gz = bazi[0]
    day_zhi = bazi[2][1]
    hour_zhi = bazi[3][1]
    q = canjian.qishu(day_zhi, hour_zhi, year_gz)
    base = q['total']
    bu = q['bu']
    if rows is None:
        rows = ge.load()
    items = []
    for yun in dayun_list:
        if not yun or len(yun) != 2:
            items.append({'运': yun, '格码': None, '命中': None, 'note': '干支不全'})
            continue
        n = ge.span(yun[1], day_zhi)          # 运支顺数至日支，含首尾
        code = int(base) + n
        hit = [r for r in rows if r['码'] == str(code) and r['部'] == bu]
        if hit:
            r = hit[0]
            items.append({'运': yun, '步数': n, '格码': code, '命中': True,
                          '部': r['部'], '页': r['页'], '男': r['男'],
                          '女': r['女'], '岁': r['岁']})
        else:
            # 落空：本部邻格备参（不混取别部）
            bk = sorted((r for r in rows if r['部'] == bu),
                        key=lambda r: ge.num(r['码']) or 0)
            lo = [r for r in bk if (ge.num(r['码']) or 0) < code]
            hi = [r for r in bk if (ge.num(r['码']) or 0) > code]
            items.append({'运': yun, '步数': n, '格码': code, '命中': None,
                          '部': bu, '页': None,
                          '男': [], '女': [], '岁': [],
                          '前格': (lo[-1]['码'], lo[-1]['页']) if lo else None,
                          '后格': (hi[0]['码'], hi[0]['页']) if hi else None})
    return {'ok': True, 'base': base, 'bu': bu, 'items': items}


def yao_label(lines, i):
    """爻名：初九/六二/…/上六"""
    yy = '九' if lines[i] else '六'
    if i == 0:
        return '初' + yy
    if i == 5:
        return '上' + yy
    return yy + POS[i]


def flip_idx_seq(j, is_yang, year_yang=True):
    """返回逐年「所变爻位」的 0 起下标序列；首年不变者记 None。
    阳爻阴年版首年变本爻，故无 None。"""
    if not is_yang:
        return [(j + k) % 6 for k in range(6)]
    if year_yang:
        return [None, (j + 3) % 6, j % 6,
                (j + 1) % 6, (j + 2) % 6, (j + 3) % 6,
                (j + 4) % 6, (j + 5) % 6, j % 6]
    return [j % 6, (j + 3) % 6, j % 6,
            (j + 1) % 6, (j + 2) % 6, (j + 3) % 6,
            (j + 4) % 6, (j + 5) % 6, j % 6]


def chain(lines, j, is_yang, year_yang=True):
    """逐年卦象。返回 [{岁, 卦名, lines, 变爻位, 变爻名, 首年不变}]"""
    cur = tuple(lines)
    idxs = flip_idx_seq(j, is_yang, year_yang)
    out = []
    for k, ix in enumerate(idxs):
        if ix is not None:
            cur = liunian.flip(cur, ix)
        out.append({
            '岁': k + 1,
            '卦': liunian.NAME[cur],
            'lines': list(cur),
            '变爻位': (ix + 1) if ix is not None else 0,
            '变爻名': yao_label(lines, ix) if ix is not None else '不变',
            '首年不变': ix is None,
        })
    return out


def build(bazi, sex='男', hour=None, year_yang=True, yuan='上'):
    res = panqi.cast(bazi, sex=sex, hour=hour, yuan=yuan)
    if not res.get('ok'):
        return res
    if 'yuandang' not in res:
        res['ok'] = False
        res['reason'] = '元堂未定，须给生时'
        return res
    j = res['yuandang'] - 1
    lines = tuple(res['lines'])
    is_yang = lines[j] == 1
    steps = chain(lines, j, is_yang, year_yang)
    return {
        'ok': True,
        'bazi': res['bazi'], 'sex': sex, 'hour': hour,
        'tian': res['tian'], 'di': res['di'],
        'tian_rest': res['tian_rest'], 'di_rest': res['di_rest'],
        'xiantian': res['gua'],
        'xiantian_lines': list(lines),
        'yuandang': res['yuandang'],
        'yuandang_name': res['yuandang_name'],
        'yuandang_yinyang': '阳爻' if is_yang else '阴爻',
        'span': 9 if is_yang else 6,
        'year_yang': year_yang,
        'houtian': (res.get('houtiang') or {}).get('gua'),
        'houtian_yao': (res.get('houtiang') or {}).get('yuandang_name'),
        'steps': steps,
        'gap': '原文只给一轮；第二轮接续之法未见，本库不推',
    }


def as_text(r):
    if not r.get('ok'):
        return '失败：' + r.get('reason', '')
    L = []
    L.append(f"四柱　{r['bazi']}　{r['sex']}命　生时{r['hour']}")
    L.append(f"天数　{r['tian']}　地数　{r['di']}")
    L.append(f"先天卦　{r['xiantian']}　元堂　{r['yuandang_name']}（{r['yuandang_yinyang']}，管{r['span']}年）")
    L.append(f"后天卦　{r['houtian']}")
    L.append('')
    L.append('元堂游年一轮：')
    for s in r['steps']:
        mark = '（首年不变）' if s['首年不变'] else f"变{s['变爻名']}"
        L.append(f"  {s['岁']}岁　{s['卦']}　{mark}")
    L.append('')
    L.append('※ ' + r['gap'])
    return '\n'.join(L)


def main():
    ap = __import__('argparse').ArgumentParser(description='河洛理数·元堂游年节律')
    ap.add_argument('bazi', nargs=4, help='年 月 日 时 四柱干支')
    ap.add_argument('--sex', default='男')
    ap.add_argument('--hour', default=None)
    ap.add_argument('--year-yin', action='store_true', help='阳爻首年取阴年版（阴见阳则必变）')
    ap.add_argument('--dayun', default=None,
                    help='兼行层大运干支，逗号分隔，如 丁巳,戊午,己未（卷六起大运，非本法）')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--svg', default=None, help='输出 SVG 路径')
    a = ap.parse_args()
    r = build(a.bazi, a.sex, a.hour, year_yang=not a.year_yin)
    if a.dayun:
        dylist = [x.strip() for x in a.dayun.split(',') if x.strip()]
        jx = jianxing(a.bazi, dylist)
        r['jianxing'] = jx
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    print(as_text(r))
    if a.dayun:
        print(_jianxing_text(r['jianxing']))
    if a.svg:
        import qiyun_canvas
        qiyun_canvas.render(r, a.svg)
        print('\nSVG 已写入 ' + a.svg)


def _jianxing_text(jx):
    if not jx.get('ok'):
        return '\n兼行层失败：' + jx.get('reason', '')
    L = ['', '兼行层（卷六起大运，非河洛本法）起数 %d，%s部：' % (jx['base'], jx['bu'])]
    for it in jx['items']:
        if it['命中'] is True:
            L.append('  %s　格码 %d（%s部 p%s）男「%s」女「%s」岁「%s」'
                     % (it['运'], it['格码'], it['部'], it['页'],
                        '／'.join(it['男']), '／'.join(it['女']), '／'.join(it['岁'])))
        elif it['命中'] is None:
            pre = '前格 %s(p%s)' % it['前格'] if it['前格'] else '无前格'
            post = '后格 %s(p%s)' % it['后格'] if it['后格'] else '无后格'
            L.append('  %s　格码 %d（%s部）落空　%s；%s'
                     % (it['运'], it['格码'], it['部'], pre, post))
        else:
            L.append('  %s　%s' % (it['运'], it.get('note', '')))
    return '\n'.join(L)


if __name__ == '__main__':
    main()
