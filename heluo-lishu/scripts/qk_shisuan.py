#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""乾坤元堂十二时试算表

按「又一本云」三画重数式，把乾/坤 × 男/女 四式的十二时元堂一次列全。
女命两式原文四个锚点（子卯、午酉）齐备，非由男命反推；惟无命例可核。

用法：python qk_shisuan.py [--alt]
      --alt 并出甲说（六画连续、子午同起）以见两说差异
"""
import sys
import panqi

HOURS = panqi.YANG_HOURS + panqi.YIN_HOURS
SEXES = [('乾', '男'), ('乾', '女'), ('坤', '女'), ('坤', '男')]
VERIFIED = {('乾', '男', '亥'), ('坤', '男', '寅'), ('坤', '男', '午'), ('坤', '男', '申')}


def old_jia(gua, hour, sex):
    """甲说：六画连续，子午同起（旧式，仅作对照）。"""
    n = panqi.YANG_HOURS.index(hour) + 1 if hour in panqi.YANG_HOURS else panqi.YIN_HOURS.index(hour) + 1
    if gua == '乾':
        return n if sex == '男' else 7 - n
    return 7 - n if sex == '男' else n


def steps(gua, sex):
    """把乙说逐时走的一版摊开：每步落哪爻、第几遍、后天卦、与原文锚点／命例校。"""
    path = panqi.qiankun_path(gua, sex)
    lines = panqi.GUA_LINES[gua]
    anc = panqi.QK_ANCHOR[(gua, sex)]
    ev = {(g, s, h): p for g, s, h, p, _ in panqi.QK_EVIDENCE}
    asc = panqi.QK_DIR[(gua, sex)] > 0
    print(f'\n{gua}·{sex}　{"自下而上" if asc else "自上而下"}　'
          f'阳时走{"下" if asc else "上"}卦（起{panqi.yao_name(lines, 0 if asc else 5)}），'
          f'阴时走{"上" if asc else "下"}卦（起{panqi.yao_name(lines, 3 if asc else 0)}）；三画一爻，走满三爻折回重数')
    print('步　时　位　爻名　遍　后天卦　　　校')
    cnt = {0: 0, 1: 0}
    for i, pos in enumerate(path):
        h = (panqi.YANG_HOURS + panqi.YIN_HOURS)[i]
        half = 0 if i < 6 else 1
        cnt[half] += 1
        times = '一' if cnt[half] <= 3 else '二'
        ht = panqi.houtian(gua, lines, pos - 1)
        note = ''
        if h in anc:
            note = '原文✓' if anc[h] == pos else f'原文✗（原文第{anc[h]}爻）'
        if (gua, sex, h) in ev:
            note += '　命例✓' if ev[(gua, sex, h)] == pos else '　命例✗'
        print(f'{i+1:<3}{h}　{pos}　{panqi.yao_name(lines, pos-1):<3}{times}　'
              f'{ht["gua"]}{ht["yuandang_name"]:<5}　{note}')


def main(alt=False, show_steps=False):
    if show_steps:
        for gua, sex in (('乾', '男'), ('乾', '女')):
            steps(gua, sex)
        print('\n注：第 4、10 步是折回重数（走满三爻回起点），故 12 时只走 6 个位、每位两遍；'
              '第 7 步换卦（阳时→阴时）。坤卦同表对调：坤女＝乾男、坤男＝乾女。')
        return
    print('乾坤元堂十二时（乙说：三画重数，每爻值二时）\n')
    head = '时　' + ''.join(f'{g}{s}　'.ljust(12) for g, s in SEXES)
    print(head)
    for h in HOURS:
        row = f'{h}　'
        for g, s in SEXES:
            i = panqi.qiankun_pos(g, h, s) - 1
            nm = panqi.yao_name(panqi.GUA_LINES[g], i)
            mark = '*' if (g, s, h) in VERIFIED else ' '
            cell = f'{nm}({i+1}){mark}'
            if alt:
                j = old_jia(g, h, s)
                if j != i + 1:
                    cell += f'甲{j}'
            row += cell.ljust(12)
        print(row)
    print('\n* 为卷七古格二十二条图上「元」位实读所见')
    if alt:
        print('甲n＝甲说该时位（仅列与乙说不同者）')

    print('\n后天卦随元位（与性别无关）：')
    for g in ('乾', '坤'):
        lines = panqi.GUA_LINES[g]
        for i in range(6):
            h = panqi.houtian(g, lines, i)
            print(f'  {g} {panqi.yao_name(lines, i)} → 后天 {h["gua"]} {h["yuandang_name"]}')
        print()


if __name__ == '__main__':
    main('--alt' in sys.argv, '--steps' in sys.argv)
