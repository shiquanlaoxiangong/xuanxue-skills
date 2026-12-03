#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""河洛理数·化工判定（起例「化工论」诸篇）

原文无成表：只有一条月份专条（七月）与若干散见语。故本器只作
「原文直断」的判定，其余给参照、不硬判。

判四事：
  ① 本月化工是何卦（七月＝离，兼坤艮）
  ② 先天卦中「入域」与否（正体／互体／伏体）
  ③ 元堂是否居化工之经卦内（「安身最宜在化工之上」）
  ④ 后天卦中尚有否（「先天有后天失，福去祸来」）

用法：
  python huagong.py --gua 同人 --yao 3 --houtian 大壮 --month 7 --term 立秋
  python huagong.py --time "YYYY-MM-DD HH:MM" --sex 女
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data', 'qili_huagong.json')

sys.path.insert(0, HERE)
import panqi  # noqa: E402

TRI = panqi.TRI
TRI_NAME = panqi.TRI_NAME


def load():
    return json.load(io.open(DATA, encoding='utf-8'))


def jing(gua, lines):
    """返回 (下卦名, 上卦名)。卦名本身是八纯卦时，上下同名。"""
    low = TRI_NAME[tuple(lines[:3])]
    up = TRI_NAME[tuple(lines[3:])]
    return low, up


def hu(gua, lines):
    """互体：二三四为下互，三四五为上互。"""
    low = TRI_NAME[tuple(lines[1:4])]
    up = TRI_NAME[tuple(lines[2:5])]
    return low, up


def fu(lines):
    """伏体：六爻全变。"""
    return [1 - x for x in lines]


def query_term(term, month):
    """按节气／月取化工。返回 (主卦列表, 兼取列表, 依据)。"""
    d = load()
    for r in d['原文直断']:
        c = r['条件']
        if '农历月' in c and month == c['农历月']:
            return r['化工'], r.get('兼取', []), r
        seg = c.get('节气段')
        if seg and term and term in seg:
            return r['化工'], r.get('兼取', []), r
    return None, None, None


def place(name_list, lines):
    """某卦在先天卦的哪些体里出现。"""
    res = []
    low, up = jing(None, lines)
    h_low, h_up = hu(None, lines)
    f_low, f_up = jing(None, fu(lines))
    for g in name_list:
        for tag, pair in (('正体', (low, up)), ('互体', (h_low, h_up)), ('伏体', (f_low, f_up))):
            if g in pair:
                res.append((g, tag))
    return res


def report(gua, yao, houtian, month, term):
    lines = panqi.GUA_LINES.get(gua)
    if lines is None:
        raise SystemExit('未知卦名「%s」。本脚本用简体卦名，如 渐／大畜／乾／坤；'
                         '六十四卦名见 scripts/panqi.py 的 GUA_LINES。' % gua)
    zhu, jian, ev = query_term(term, month)
    print('化工判定　先天 %s　元堂 第%d爻　后天 %s　农历 %d 月　节气 %s'
          % (gua, yao, houtian or '—', month, term or '—'))
    print('=' * 62)

    low, up = jing(gua, lines)
    print('先天  上%s 下%s　（纳甲内卦即下卦）' % (up, low))
    if not zhu:
        print('  本月化工：原文无直断（只有七月与冬至—春分、夏至、春三条）')
        d = load()
        print('  参照（本文归纳，不作判）：%s'
              % '；'.join('%s→%s' % (x['季'], '/'.join(x['卦'])) for x in d['本文归纳']['表']))
        return None

    print('  本月化工：%s%s' % ('／'.join(zhu),
                          ('（兼取 %s）' % '／'.join(jian)) if jian else ''))
    print('  依据（%s）：%s' % (ev['出处'], ev['原文'][:110] + ('…' if len(ev['原文']) > 110 else '')))

    hit = place(zhu, lines)
    hit_j = place(jian, lines) if jian else []
    print()
    if hit:
        print('  ② 入域：是　' + '、'.join('%s在%s' % t for t in hit))
    else:
        print('  ② 入域：否　（正体、互体、伏体皆无%s）' % '／'.join(zhu))
    if jian:
        print('     兼取：%s' % ('有　' + '、'.join('%s在%s' % t for t in hit_j) if hit_j
                              else '无（原文谓坤艮气旺则功名显达，此佐不备）'))

    # ③ 安身
    if hit:
        g = [h[0] for h in hit if h[1] == '正体']
        pos = '下卦' if yao <= 3 else '上卦'
        if g and g[0] == (low if yao <= 3 else up):
            print('  ③ 安身：元堂第%d爻在%s（%s）之内　＝ 安身在化工之上 ✓'
                  % (yao, pos, low if yao <= 3 else up))
        else:
            print('  ③ 安身：元堂第%d爻在%s，非化工所在之经卦　＝ 安身不在化工上' % (yao, pos))
    else:
        print('  ③ 安身：无化工可依')

    # ④ 后天
    if houtian:
        hl = panqi.GUA_LINES[houtian]
        h_hit = place(zhu, hl)
        print()
        if h_hit:
            print('  ④ 后天 %s：仍有%s（%s）' % (houtian, '／'.join(zhu),
                                          '、'.join('%s在%s' % t for t in h_hit)))
        else:
            print('  ④ 后天 %s：正、互、伏皆无%s' % (houtian, '／'.join(zhu)))
        if hit and not h_hit:
            print('     → 先天有、后天失：原文「必福去祸来」（富贵在前、失落在后）')
        elif not hit and h_hit:
            print('     → 先天无、后天有：原文「于贫贱中忽然富贵，得之若惊」')
        elif hit and h_hit:
            print('     → 先后天俱有：原文「必主富贵荣华」')
        else:
            print('     → 先后天俱无：原文「根基不得化工者，灾重也」（须并看卦名）')
    return {'zhu': zhu, 'jian': jian, 'hit': hit, 'hit_jian': hit_j}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gua')
    ap.add_argument('--yao', type=int)
    ap.add_argument('--houtian')
    ap.add_argument('--month', type=int)
    ap.add_argument('--term')
    ap.add_argument('--time')
    ap.add_argument('--sex', default='男')
    a = ap.parse_args()

    if a.time:
        from lunar_python import Solar
        import datetime
        dt = datetime.datetime.strptime(a.time, '%Y-%m-%d %H:%M')
        s = Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, 0)
        lu = s.getLunar()
        ec = lu.getEightChar()
        bz = [ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()]
        hour = ec.getTime()[1]
        r = panqi.cast(bz, a.sex, hour)
        jq = lu.getPrevJieQi(True)
        term = jq.getName()
        month = abs(lu.getMonth())
        print('四柱：%s　%s　农历 %d 月　上一节气 %s' % (' '.join(bz), a.sex, month, term))
        report(r['gua'], r['yuandang'], r['houtiang']['gua'], month, term)
    else:
        if not a.gua:
            ap.error('缺参数：须给 --gua，或改用 --time YYYY-MM-DD HH:MM 走四柱起盘。'
                     '\n例：python huagong.py --gua 渐 --yao 4 --houtian 大畜 --month 9 --term 寒露')
        report(a.gua, a.yao, a.houtian, a.month, a.term)


if __name__ == '__main__':
    main()
