# -*- coding: utf-8 -*-
"""河洛理数·卷六「金锁银匙歌」起数法

据卷六原文逐句释明（水、火、木、金、土五部各一遍）归纳：

  1 虚加二千于千位（祖）。
  2 日至生时百中数：日支顺数至时支，得字数目 ×100，加于百位。
  3 时日皆从子上轮：日支自子顺数至本支得数、时支自子顺数至本支得数，
    二者相加，十位入十位、个位入零位。
  4 年上纳音：属水、属火者加 27；属木、属金者不加；属土者加 50。
  5 纳音配数：水 1、火 2、木 3、金 4、土 5，加之。
  6 得数即格码，按年上纳音所属之部去寻诗断。
  7 逆数另成一榜：不用「日至生时」，改用「时支顺数至日支」，其余全同。
  8 起大运：以「大运地支」替时支。
  9 起流年：以「流年太岁地支」替日支、以「大运地支」替时支。

第 2 步的「隔几字」按含首尾计：戌至寅作五（戌亥子丑寅），
卯至巳作三，申至申作十三（满一轮仍进一），此点由原文五例互校而定。
"""
import sys, os

ZHI = '子丑寅卯辰巳午未申酉戌亥'
GAN = '甲乙丙丁戊己庚辛壬癸'
JI = {z: i for i, z in enumerate(ZHI)}

# 六十甲子纳音五行（只取五行）
_NAYIN_SEQ = [
    '金金火火木木土土金金', '火火水水土土木木水水',
    '土土火火木木水水金金', '火火水土土金金木木',
    '水水土土火火木木水水',
]
_NAMES = ['海中金', '炉中火', '大林木', '路旁土', '剑锋金', '山头火', '涧下水', '城头土',
          '白蜡金', '杨柳木', '泉中水', '屋上土', '霹雳火', '松柏木', '长流水', '沙中金',
          '山下火', '平地木', '壁上土', '金箔金', '覆灯火', '天河水', '大驿土', '钗钏金',
          '桑柘木', '大溪水', '沙中土', '天上火', '石榴木', '大海水']
NAYIN = {}
for i in range(60):
    NAYIN[GAN[i % 10] + ZHI[i % 12]] = _NAMES[i // 2][-1]


def jiazi_index(gz):
    g, z = GAN.index(gz[0]), JI[gz[1]]
    for i in range(60):
        if i % 10 == g and i % 12 == z:
            return i
    raise ValueError(gz)


def nayin(gz):
    return NAYIN[gz]


def _zi_count(z):
    """自子顺数至本支的字数（子＝1）。"""
    return JI[z] + 1


def _span(a, b):
    """a 顺数至 b 的字数，含首尾；同支作 13。"""
    d = (JI[b] - JI[a]) % 12
    return 13 if d == 0 else d + 1


def qishu(day_zhi, hour_zhi, year_gz, reverse=False):
    """起数。返回 dict：total、部、分项。"""
    base = 2000
    # 顺数＝日支数至时支；逆数＝时支数至日支
    seg = _span(day_zhi, hour_zhi) * 100 if not reverse else _span(hour_zhi, day_zhi) * 100
    zi = _zi_count(day_zhi) + _zi_count(hour_zhi)
    ny = nayin(year_gz)
    add27 = 27 if ny in '水火' else 0
    add50 = 50 if ny == '土' else 0
    pei = {'水': 1, '火': 2, '木': 3, '金': 4, '土': 5}[ny]
    # zi 的十位进十位、个位进零位，故原值即入
    total = base + seg + zi + add27 + add50 + pei
    return {
        'total': total,
        'code': f'{total:04d}',
        'bu': ny,
        'nayin': ny,
        'items': {'祖二千古': base, '日至生时': seg, '子上轮': zi,
                  '纳音加减': add27 + add50, '纳音配数': pei},
        'reverse': reverse,
    }


def 部名(wx):
    return {'水': '水部', '火': '火部', '木': '木部', '金': '金部', '土': '土部'}[wx]


# 原文五例（卷六逐句释明所载，水/火/木/金/土各一）
# (年, 月, 日, 时, 原文格码, 部, 命主, 是否原刻直接吻合)
# 木部一例，原刻作「三三一三」，按法算得 2313，且原文自述「二千三百一十」加三，
# 与 2313 合；故判原刻「三」為「二」之訛。此例不作「验过」，只作「经本书内证校正后吻合」。
CASES = [
    ('乙卯', '戊子', '壬戌', '壬寅', 2542, '水部', '武將', True),
    ('丙寅', '戊戌', '壬戌', '辛丑', 2442, '火部', '參政', True),
    ('壬子', '癸丑', '己卯', '己巳', 2313, '木部', '狀元（原刻三三一三）', False),
    ('壬申', '己酉', '戊申', '庚申', 3322, '金部', '唐狀元', True),
    ('庚午', '癸未', '癸亥', '乙卯', 2571, '土部', '趙尚書', True),
]

# 整理者按语四例（排印本 p545–546，逐句写明算式，非抄原书，故为独立外证）
# (年, 月, 日, 时, 按语所得格码, 部, 命主)
REVIEW_CASES = [
    ('丁卯', '己酉', '辛巳', '己亥', 2747, '火部', '明嘉靖帝'),
    ('丙子', '辛丑', '癸亥', '乙卯', 2544, '水部', '苏东坡'),
    ('丙戌', '戊戌', '戊寅', '丙辰', 2363, '土部', '一生辛苦之造'),
    ('庚辰', '乙酉', '丁丑', '乙巳', 2512, '金部', '夭亡之造'),
]

# 逆数两榜（原文只给水部、火部、土部各一）
REV_CASES = [
    ('乙卯', '戊子', '壬戌', '壬寅', 2942, '水部'),
    ('丙寅', '戊戌', '壬戌', '辛丑', 3042, '火部'),
    ('庚午', '癸未', '癸亥', '乙卯', 2971, '土部'),
]


def selftest():
    ok = direct = 0
    for y, m, d, h, want, bu, who, is_direct in CASES:
        r = qishu(d[1], h[1], y)
        good = r['total'] == want
        ok += good
        direct += good and is_direct
        tag = 'PASS' if good and is_direct else ('PASS(校)' if good else 'FAIL')
        print(tag,
              f"{y} {m} {d} {h}  →  {r['code']} {部名(r['bu'])}  "
              f"（原文 {want} {bu}，{who}）")
        if not good:
            print('     分项', r['items'])
    print(f'\n顺数：原刻直接吻合 {direct}/{len(CASES)}；含经内证校正者 {ok}/{len(CASES)}')
    ok2 = 0
    for y, m, d, h, want, bu in REV_CASES:
        r = qishu(d[1], h[1], y, reverse=True)
        good = r['total'] == want
        ok2 += good
        print(('PASS' if good else 'FAIL'),
              f"{y} {m} {d} {h} 逆數 → {r['code']} {部名(r['bu'])}（原文 {want} {bu}）")
    print(f'逆数 {ok2}/{len(REV_CASES)}')
    ok3 = 0
    print()
    for y, m, d, h, want, bu, who in REVIEW_CASES:
        r = qishu(d[1], h[1], y)
        good = r['total'] == want
        ok3 += good
        print(('PASS' if good else 'FAIL'),
              f"{y} {m} {d} {h}  →  {r['code']} {部名(r['bu'])}  "
              f"（整理者按语 {want} {bu}，{who}）")
    print(f'整理者按语独立算例 {ok3}/{len(REVIEW_CASES)}')
    return ok == len(CASES) and ok2 == len(REV_CASES) and ok3 == len(REVIEW_CASES) and direct >= 4


if __name__ == '__main__':
    if len(sys.argv) >= 4:
        y, d, h = sys.argv[1], sys.argv[2], sys.argv[3]
        r = qishu(d[1], h[1], y)
        print(f"{y} {d} {h} → 格碼 {r['code']}，{部名(r['bu'])}（纳音{r['nayin']}）")
        print('  分项', r['items'])
        r2 = qishu(d[1], h[1], y, reverse=True)
        print(f"  逆數 {r2['code']}，{部名(r2['bu'])}")
    else:
        ok = selftest()
        print('\n总判定', 'PASS' if ok else 'FAIL')
