# -*- coding: utf-8 -*-
"""河洛理数·卷五「月卦」——据《河洛真数》起例卷上「起月卦例」

原文两条，并存：
  主文 ：「凡起月卦，就年卦中前一位起，单月变爻，双月变应爻。」
  秘诀 ：「此例亦是，但要从人所生之月准正月起，如起日卦一般，数至十二月毕。
          若正月则是下年正月也。此说方合节气。」

甲式（历法版，锚在历法正月）：本模块 month_gua()
乙式（生月版，锚在命主生月）：month_gua_by_birth()

推法
  单月链：正月＝年卦变「元堂下一爻」，此后元堂随卦逐位前进，每次变当前元堂的下一爻。
          走满六步（至十一月）六爻全翻，故十一月恒为本卦错卦。
  双月  ：取前一个单月卦的应爻（元堂±3）变之，不动单月链。
  乙式与甲式同一条生成序列，只是把「正月」这个标签挪到生月上 —— 纯轮转，不改推法。
  故 乙式[历法月 m] = 甲式[序号 (m-(M-1)) mod 12]。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from liunian import LINES, NAME, flip

MONTHS = ['正', '二', '三', '四', '五', '六', '七', '八', '九', '十', '十一', '十二']


def month_seq(year_gua, j):
    """甲式：返回长度 12 的序列，索引 0 = 正月。"""
    cur, pos = LINES[year_gua], j
    out = []
    for m in range(12):
        if m % 2 == 0:                       # 单月（正、三、五…）
            pos = (pos + 1) % 6
            cur = flip(cur, pos)
            odd_cur, odd_pos = cur, pos
            out.append(NAME[cur])
        else:                                 # 双月：取上一单月卦的应爻
            e = (odd_pos + 3) % 6
            out.append(NAME[flip(odd_cur, e)])
    return out


def month_gua(year_gua, j):
    """甲式（历法版）：按历法正月起。返回 12 个月（正…十二）的卦名。"""
    return month_seq(year_gua, j)


def month_gua_by_birth(year_gua, j, birth_month):
    """乙式（生月版）：以命主生月准作正月起。返回 12 个月的卦名（仍按历法月排列）。"""
    if not 1 <= birth_month <= 12:
        raise ValueError('生月须 1–12')
    s = month_seq(year_gua, j)
    shift = (birth_month - 1) % 12
    return [s[(m - shift) % 12] for m in range(12)]


def parity_by_birth(birth_month):
    """乙式下，历法各月的单／双属性（生月＝正月＝单）。"""
    return ['单' if (m - (birth_month - 1)) % 12 % 2 == 0 else '双' for m in range(12)]


# 影印可读的两行（识典 NA09030 卷五第 1 叶）
SELFTEST = [
    # 乾初九：影印「正同 …妄 …益 …復」及二離、四隨、八損、十夷、十二豫
    ('乾', 0, {'正': '同人', '二': '離', '三': '无妄', '四': '隨', '五': '益',
               '六': '觀', '七': '頤', '八': '損', '九': '復', '十': '明夷', '十一': '坤', '十二': '豫'}),
    # 乾九二：影印「正履」「二兌」「四渙」及損、臨、師
    ('乾', 1, {'正': '履', '二': '兌', '五': '損', '七': '臨', '九': '師'}),
]

# 乙式自洽检查：生月那一格必须等于甲式的正月格
def _selfcheck_birth():
    ok = 0
    for g in ('乾', '坤', '同人', '觀', '泰'):
        for j in range(6):
            a = month_gua(g, j)
            for M in (1, 2, 6, 12):
                b = month_gua_by_birth(g, j, M)
                ok += (b[M - 1] == a[0])
                # 轮转等价：乙式在生月的后继应与甲式正月的后继一致
                ok += (b[M % 12] == a[1])
    return ok


def selftest():
    ok = 0
    for g, j, want in SELFTEST:
        got = month_gua(g, j)
        bad = [(m, v, got[MONTHS.index(m)]) for m, v in want.items() if got[MONTHS.index(m)] != v]
        ok += not bad
        print(('PASS' if not bad else 'FAIL'), f'甲式 {g}·{["初","二","三","四","五","上"][j]}',
              ' '.join(f'{m}{x}' for m, x in zip(MONTHS, got)))
        if bad:
            print('   不符:', bad)
    n = _selfcheck_birth()
    print(f'甲式影印自检 {ok}/{len(SELFTEST)}；乙式轮转自洽 {n}/240')
    print('\n乙式示例：乾·初九（元堂在初），生月＝四月')
    a = month_gua('乾', 0)
    b = month_gua_by_birth('乾', 0, 4)
    print('  历法月   ' + ' '.join(f'{m:>2}' for m in MONTHS))
    print('  甲式     ' + ' '.join(f'{x:>2}' for x in a))
    print('  乙式     ' + ' '.join(f'{x:>2}' for x in b))
    print('  单双     ' + ' '.join(f'{x:>2}' for x in parity_by_birth(4)))


if __name__ == '__main__':
    selftest()
