# -*- coding: utf-8 -*-
"""生成卷五月卦全表（64卦×6爻×12月）

用法：
  python gen_v5.py                # 甲式（历法正月起），写 data/yuegua_64x6.json
  python gen_v5.py --birth 4      # 乙式（生月四月准作正月），写 data/yuegua_birth4.json

乙式与甲式是同一序列整轮轮转，故不预存十二份；按需生成即可。
"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from liunian import ORDER, LINES
from yuegua import month_gua, month_gua_by_birth, parity_by_birth, MONTHS
from gen_v4 import mark

ROOT = os.path.dirname(HERE)


def build(birth=None):
    data = []
    for g in ORDER:
        rows = []
        for j in range(6):
            seq = month_gua(g, j) if birth is None else month_gua_by_birth(g, j, birth)
            rows.append({'yao': mark(g, j), 'idx': j,
                         'months': dict(zip(MONTHS, seq))})
        data.append({'gua': g, 'rows': rows})
    return data


def main():
    birth = None
    if '--birth' in sys.argv:
        birth = int(sys.argv[sys.argv.index('--birth') + 1])
        if not 1 <= birth <= 12:
            raise SystemExit('生月须 1–12')
    data = build(birth)
    tag = '甲式' if birth is None else f'乙式·生月{MONTHS[birth-1]}'
    fn = 'yuegua_64x6.json' if birth is None else f'yuegua_birth{birth:02d}.json'
    json.dump(data, open(os.path.join(ROOT, 'data', fn), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    n = sum(len(r['months']) for g in data for r in g['rows'])
    print(f'{tag}：64 卦 384 行 × 12 月 = {n} 个卦名 → data/{fn}')
    if birth:
        print('单双 ' + ' '.join(f'{x:>2}' for x in parity_by_birth(birth)))
    for gname in ['乾', '坤', '同人']:
        g = next(x for x in data if x['gua'] == gname)
        print(f'\n== {gname} ==')
        for r in g['rows']:
            print(f"  {r['yao']}: " + ' '.join(f'{m}{r["months"][m]}' for m in MONTHS))


if __name__ == '__main__':
    main()
