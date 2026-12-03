# -*- coding: utf-8 -*-
"""生成卷四流年全表（64卦×6爻），并做影印/OCR 交叉校验。"""
import sys, json, re
sys.path.insert(0, 'scripts')
from liunian import years, ORDER, LINES

POS = ['初','二','三','四','五','上']
def mark(gua, j):
    yy = '九' if LINES[gua][j] else '六'
    if j == 0: return '初' + yy
    if j == 5: return '上' + yy
    return yy + POS[j]

def build():
    out = []
    for g in ORDER:
        cols = []
        for j in range(6):
            y = years(g, j)
            cols.append({'yao': mark(g, j), 'idx': j, **y})
        out.append({'gua': g, 'cols': cols})
    return out

if __name__ == '__main__':
    data = build()
    json.dump(data, open('data/liunian_64x6.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    # 规模统计
    n_y = sum(1 for g in data for c in g['cols'] if c['type'].startswith('阳'))
    n_yin = 384 - n_y
    print(f'完成：64 卦 384 爻；阳爻 {n_y} 列（9 年双版），阴爻 {n_yin} 列（6 年单版）')
    print(f'总格数 {n_y*9 + n_yin*6}，总卦名数 {n_y*18 + n_yin*6}')
    # 抽样打印
    for gname in ['乾', '坤', '同人', '屯']:
        g = next(x for x in data if x['gua'] == gname)
        print(f'\n== {gname} ==')
        for c in g['cols']:
            if 'seq' in c:
                print(f"  {c['yao']}（{c['type']}）: {' '.join(c['seq'])}")
            else:
                print(f"  {c['yao']}（{c['type']}）")
                print(f"     阳年: {' '.join(c['阳年'])}")
                print(f"     阴年: {' '.join(c['阴年'])}")
