# -*- coding: utf-8 -*-
"""查流年卦 / 月卦。

用法：
  python chaxun.py 流年 乾 初九              整列（阳爻九年两榜 / 阴爻六年一榜）
  python chaxun.py 流年 乾 初九 3            第3年·阳年版
  python chaxun.py 流年 乾 初九 3 --yin      第3年·阴年版
  python chaxun.py 月卦 乾 初九              甲式（历法正月起）十二月
  python chaxun.py 月卦 乾 初九 --birth 4    甲乙两式并出，生月＝四月
  python chaxun.py 月卦 乾                   六爻全列，甲式
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from liunian import years, LINES, ORDER
from yuegua import month_gua, month_gua_by_birth, parity_by_birth, MONTHS

POS = ['初', '二', '三', '四', '五', '上']


def yao_names(gua):
    ls = LINES[gua]
    out = []
    for j in range(6):
        y = '九' if ls[j] else '六'
        out.append(('初' + y) if j == 0 else ('上' + y) if j == 5 else (y + POS[j]))
    return out


def find_yao(gua, name):
    ns = yao_names(gua)
    if name in ns:
        return ns.index(name)
    raise SystemExit(f'{gua} 无「{name}」；本卦六爻为 ' + ', '.join(ns))


def argval(flag, default=None):
    if flag in sys.argv:
        i = sys.argv.index(flag)
        if i + 1 < len(sys.argv):
            return int(sys.argv[i + 1])
    return default


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    kind, gua = sys.argv[1], sys.argv[2]
    if gua not in LINES:
        raise SystemExit(f'无此卦：{gua}')
    args = [a for a in sys.argv[3:] if not a.startswith('--') and not a.isdigit()]
    name = args[0] if args else None

    # ---------------- 月卦 ----------------
    if kind == '月卦':
        birth = argval('--birth')
        js = [find_yao(gua, name)] if name else list(range(6))
        hdr = '历法月 ' + ' '.join(f'{m:>2}' for m in MONTHS)
        for j in js:
            a = month_gua(gua, j)
            print(f'\n【{gua}·{yao_names(gua)[j]}】')
            print('  甲式   ' + ' '.join(f'{x:>2}' for x in a))
            if birth:
                b = month_gua_by_birth(gua, j, birth)
                print('  乙式   ' + ' '.join(f'{x:>2}' for x in b))
                print('  单双   ' + ' '.join(f'{x:>2}' for x in parity_by_birth(birth)))
        if birth:
            print(f'\n{hdr}')
            print(f'（乙式：生月＝{MONTHS[birth-1]}月准作正月起，故该格与甲式正月同卦）')
        return

    # ---------------- 流年 ----------------
    if name is None:
        for j in range(6):
            y = years(gua, j)
            print(f'{gua}·{yao_names(gua)[j]}')
            if 'seq' in y:
                print('   阴爻六年 ' + ' '.join(y['seq']))
            else:
                print('   阳年九载 ' + ' '.join(y['阳年']))
                print('   阴年九载 ' + ' '.join(y['阴年']))
        return

    j = find_yao(gua, name)
    y = years(gua, j)
    tail = [a for a in sys.argv[3:] if a.isdigit()]
    n = int(tail[-1]) if tail else None
    if 'seq' in y:
        print(f'{gua}{name}（阴爻六年）')
        print('  ' + ' '.join(y['seq']))
        if n:
            print(f'  第{n}年 →', y['seq'][n - 1] if 1 <= n <= 6 else '超出六年')
        return
    yin = '--yin' in sys.argv
    seq = y['阴年'] if yin else y['阳年']
    print(f'{gua}{name}（阳爻九年·{"阴年" if yin else "阳年"}榜）')
    print('  ' + ' '.join(seq))
    if n:
        print(f'  第{n}年 →', seq[n - 1] if 1 <= n <= 9 else '超出九年')


if __name__ == '__main__':
    main()
