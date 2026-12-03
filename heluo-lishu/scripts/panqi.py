#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""河洛理数·真数 合璧排盘器

法出《河洛真数》起例卷（万历辛卯李学诗校本）：
  天干取纳甲数，地支取生成二数；奇入天数，偶入地数；
  天数除二十五、地数除三十（不足三十除二十）还其正数，余数取卦；
  阳男阴女天数卦在外居上，阴男阳女在内居下，二卦相荡成先天卦；
  依生时定元堂爻；元堂爻变、内外卦互换，得后天卦。

用法：
  python panqi.py 甲寅 甲戌 己卯 壬申 --sex 男 --hour 申
  python panqi.py --selftest
"""
import argparse
import json
import os

# 天干纳甲数（河图）：戊一、乙癸二、庚三、辛四、壬甲六、丁七、丙八、己九
GAN_NUM = {'甲': 6, '乙': 2, '丙': 8, '丁': 7, '戊': 1, '己': 9, '庚': 3, '辛': 4, '壬': 6, '癸': 2}
# 地支生成数（洛书）：亥子一六、寅卯三八、巳午二七、申酉四九、辰戌丑未五十
ZHI_NUM = {'子': (1, 6), '亥': (1, 6), '寅': (3, 8), '卯': (3, 8),
           '巳': (2, 7), '午': (2, 7), '申': (4, 9), '酉': (4, 9),
           '辰': (5, 10), '戌': (5, 10), '丑': (5, 10), '未': (5, 10)}
# 余数取卦：一坎 二坤 三震 四巽 五寄宫 六乾 七兑 八艮 九离
NUM_GUA = {1: '坎', 2: '坤', 3: '震', 4: '巽', 5: None, 6: '乾', 7: '兑', 8: '艮', 9: '离'}
# 八卦六爻，自初至上；1 为阳爻
GUA_LINES = {
    '乾': [1, 1, 1, 1, 1, 1], '坤': [0, 0, 0, 0, 0, 0],
    '屯': [1, 0, 0, 0, 1, 0], '蒙': [0, 1, 0, 0, 0, 1],
    '需': [1, 1, 1, 0, 1, 0], '讼': [0, 1, 0, 1, 1, 1],
    '师': [0, 1, 0, 0, 0, 0], '比': [0, 0, 0, 0, 1, 0],
    '小畜': [1, 1, 1, 0, 1, 1], '履': [1, 1, 0, 1, 1, 1],
    '泰': [1, 1, 1, 0, 0, 0], '否': [0, 0, 0, 1, 1, 1],
    '同人': [1, 0, 1, 1, 1, 1], '大有': [1, 1, 1, 1, 0, 1],
    '谦': [0, 0, 1, 0, 0, 0], '豫': [0, 0, 0, 1, 0, 0],
    '随': [1, 0, 0, 1, 1, 0], '蛊': [0, 1, 1, 0, 0, 1],
    '临': [1, 1, 0, 0, 0, 0], '观': [0, 0, 0, 0, 1, 1],
    '噬嗑': [1, 0, 0, 1, 0, 1], '贲': [1, 0, 1, 0, 0, 1],
    '剥': [0, 0, 0, 0, 0, 1], '复': [1, 0, 0, 0, 0, 0],
    '无妄': [1, 0, 0, 1, 1, 1], '大畜': [1, 1, 1, 0, 0, 1],
    '颐': [1, 0, 0, 0, 0, 1], '大过': [0, 1, 1, 1, 1, 0],
    '坎': [0, 1, 0, 0, 1, 0], '离': [1, 0, 1, 1, 0, 1],
    '咸': [0, 0, 1, 1, 1, 0], '恒': [0, 1, 1, 1, 0, 0],
    '遁': [0, 0, 1, 1, 1, 1], '大壮': [1, 1, 1, 1, 0, 0],
    '晋': [0, 0, 0, 1, 0, 1], '明夷': [1, 0, 1, 0, 0, 0],
    '家人': [1, 0, 1, 0, 1, 1], '睽': [1, 1, 0, 1, 0, 1],
    '蹇': [0, 0, 1, 0, 1, 0], '解': [0, 1, 0, 1, 0, 0],
    '损': [1, 1, 0, 0, 0, 1], '益': [1, 0, 0, 0, 1, 1],
    '夬': [1, 1, 1, 1, 1, 0], '姤': [0, 1, 1, 1, 1, 1],
    '萃': [0, 0, 0, 1, 1, 0], '升': [0, 1, 1, 0, 0, 0],
    '困': [0, 1, 0, 1, 1, 0], '井': [0, 1, 1, 0, 1, 0],
    '革': [1, 0, 1, 1, 1, 0], '鼎': [0, 1, 1, 1, 0, 1],
    '震': [1, 0, 0, 1, 0, 0], '艮': [0, 0, 1, 0, 0, 1],
    '渐': [0, 0, 1, 0, 1, 1], '归妹': [1, 1, 0, 1, 0, 0],
    '丰': [1, 0, 1, 1, 0, 0], '旅': [0, 0, 1, 1, 0, 1],
    '巽': [0, 1, 1, 0, 1, 1], '兑': [1, 1, 0, 1, 1, 0],
    '涣': [0, 1, 0, 0, 1, 1], '节': [1, 1, 0, 0, 1, 0],
    '中孚': [1, 1, 0, 0, 1, 1], '小过': [0, 0, 1, 1, 0, 0],
    '既济': [1, 0, 1, 0, 1, 0], '未济': [0, 1, 0, 1, 0, 1],
}
LINES_GUA = {tuple(v): k for k, v in GUA_LINES.items()}
TRI = {'乾': (1, 1, 1), '坤': (0, 0, 0), '震': (1, 0, 0), '巽': (0, 1, 1),
       '坎': (0, 1, 0), '离': (1, 0, 1), '艮': (0, 0, 1), '兑': (1, 1, 0)}
TRI_NAME = {v: k for k, v in TRI.items()}
YANG_HOURS = ['子', '丑', '寅', '卯', '辰', '巳']
YIN_HOURS = ['午', '未', '申', '酉', '戌', '亥']
GAN_YANG = set('甲丙戊庚壬')
YUAN = {  # 上元/中元/下元寄宫（遇五数）
    '上': {'男': '艮', '女': '坤'},
    '下': {'男': '离', '女': '兑'},
}


def take_gua(n, yuan='上', sex='男', year_gan='甲', raw=None):
    """余数取卦，处理遇五寄宫、遇十不用。余数为零时回退用原数。"""
    if n == 0 and raw:
        n = raw
    if n <= 0:
        return None, '零数无卦'
    if n % 10 == 0:          # 遇十不用：十用一，二十用二，三十用三
        n = n // 10
    else:
        n = n % 10
    if n == 5:
        if 5 * 0:  # 占位
            pass
        if yuan == '中':
            yang_nan = year_gan in GAN_YANG and sex == '男'
            yin_nv = year_gan not in GAN_YANG and sex == '女'
            g = '坤' if (yang_nan or yin_nv) else '艮'
        else:
            g = YUAN[yuan][sex]
        return g, f'余五寄宫（{yuan}元{sex}寄{g}）'
    return NUM_GUA.get(n), ''


def cast(bazi, sex='男', hour=None, yuan='上'):
    gans = [b[0] for b in bazi]
    zhis = [b[1] for b in bazi]
    tian = di = 0
    detail = []
    for g, z in zip(gans, zhis):
        gn = GAN_NUM[g]
        z1, z2 = ZHI_NUM[z]
        parts = [gn, z1, z2]
        for x in parts:
            if x % 2 == 1:
                tian += x
            else:
                di += x
        detail.append(f'{g}{z}: 干{gn} 支{z1},{z2}')
    t_rest = tian - 25 if tian >= 25 else tian
    if di >= 30:
        d_rest = di - 30
    elif di >= 20:
        d_rest = di - 20
    elif di >= 10:
        d_rest = di - 10
    else:
        d_rest = di
    tg, tnote = take_gua(t_rest, yuan, sex, gans[0], tian)
    dg, dnote = take_gua(d_rest, yuan, sex, gans[0], di)
    if not tg or not dg:
        return {'ok': False, 'reason': f'卦未定 天数卦={tg} 地数卦={dg}', 'detail': detail}

    yang_nan = gans[0] in GAN_YANG and sex == '男'
    yin_nv = gans[0] not in GAN_YANG and sex == '女'
    tian_out = yang_nan or yin_nv      # 阳男阴女：天数卦在外居上
    up, low = (tg, dg) if tian_out else (dg, tg)
    gua = up + low
    lines = TRI[low] + TRI[up]
    gua_name = LINES_GUA.get(tuple(lines))

    res = {
        'ok': True, 'bazi': ' '.join(bazi), 'sex': sex, 'hour': hour, 'yuan': yuan,
        'tian': tian, 'di': di, 'tian_rest': t_rest, 'di_rest': d_rest,
        'tian_gua': tg, 'di_gua': dg, 'tian_note': tnote, 'di_note': dnote,
        'tian_out': tian_out, 'up': up, 'low': low, 'gua': gua_name,
        'lines': lines, 'detail': detail,
    }
    if hour:
        yao_i = yuandang(gua_name, lines, hour, sex)
        if yao_i is not None:
            res['yuandang'] = yao_i + 1
            res['yuandang_name'] = yao_name(lines, yao_i)
            res['houtiang'] = houtian(gua_name, lines, yao_i)
    return res


def yao_name(lines, i):
    pos = ['初', '二', '三', '四', '五', '上']
    yy = '九' if lines[i] else '六'
    if i == 0:
        return '初' + yy
    if i == 5:
        return '上' + yy
    return yy + pos[i]


# 乾坤元堂方向：+1 自下而上，−1 自上而下（「又一本」男乾/女坤自下而上，女乾/男坤自上而下）
QK_DIR = {('乾', '男'): +1, ('坤', '女'): +1, ('乾', '女'): -1, ('坤', '男'): -1}

# 「又一本」明给的爻位锚点（子卯、午酉各四卦），用于互校，非推
QK_ANCHOR = {
    ('乾', '男'): {'子': 1, '卯': 1, '午': 3, '酉': 3},
    ('乾', '女'): {'子': 6, '卯': 6, '午': 3, '酉': 3},
    ('坤', '女'): {'子': 1, '卯': 1, '午': 4, '酉': 4},
    ('坤', '男'): {'子': 6, '卯': 6, '午': 3, '酉': 3},
}


def qiankun_path(gua, sex):
    """按乙说把十二时逐步走一遍，返回 12 个落位（1–6，子…亥）。

    走法三条：
      一、半日一卦：阳时（子丑寅卯辰巳）走一卦，阴时（午未申酉戌亥）走另一卦；
      二、三画一爻：每步进一爻，走满三爻即折回起点再走一遍——此即「重数」；
      三、起点与走向由方向定：
            自下而上（乾男、坤女）阳时起初、阴时起四，向上；
            自上而下（乾女、坤男）阳时起上、阴时起三，向下。
    折回不跨半日：走满三爻回到本半日起点，不乱入另半日。
    """
    ascend = QK_DIR[(gua, sex)] > 0
    step = 1 if ascend else -1
    path = []
    for half in (0, 1):
        start = (1 if half == 0 else 4) if ascend else (6 if half == 0 else 3)
        pos = start
        for i in range(6):
            path.append(pos)
            pos += step
            if i % 3 == 2:          # 走满三爻，折回起点，重数再走
                pos = start
    return path


def qiankun_pos(gua, hour, sex):
    """乾坤元堂专式，返回爻位 1–6。只取 qiankun_path 的第几时，不再另立公式。"""
    i = YANG_HOURS.index(hour) if hour in YANG_HOURS else 6 + YIN_HOURS.index(hour)
    return qiankun_path(gua, sex)[i]


# 乾坤元堂的实测依据：卷七古格二十二条中乾坤四例，图上「元」所标之位
QK_EVIDENCE = [
    ('乾', '男', '亥', 6, '古格四 p583（变卦履，元在正卦上九）'),
    ('坤', '男', '寅', 4, '古格五 p583（变卦复，元在正卦六四）'),
    ('坤', '男', '午', 3, '古格六 p583（变卦剥，元在正卦六三）'),
    ('坤', '男', '申', 1, '古格二十二 p591（变卦豫，元在正卦初六）'),
]


def yuandang(gua_name, lines, hour, sex='男'):
    """取元堂爻，依起例卷上《定元堂式》七条：
      一阳/一阴之卦：前二时同在本爻，第三时起寄另一类（自本爻之后顺行）；
      二阳/二阴之卦：四次往复（重数），第五时起寄位；
      三阳三阴之卦：只在本类往复，无寄位；
      四阴四阳、五阴五阳之卦：有寄位，无重数。
    乾坤为门户，不入七条，走 qiankun_pos。"""
    if gua_name in ('乾', '坤'):
        return qiankun_pos(gua_name, hour, sex) - 1
    if hour in YANG_HOURS:
        n, want = YANG_HOURS.index(hour) + 1, 1
    else:
        n, want = YIN_HOURS.index(hour) + 1, 0
    idx = [i for i, v in enumerate(lines) if v == want]
    if not idx:
        return None

    def seq_after(p):
        return [(p + d) % 6 for d in range(1, 7) if lines[(p + d) % 6] != want]

    k = len(idx)
    if k == 3:
        return idx[(n - 1) % 3]
    if k == 1:
        if n <= 2:
            return idx[0]
        cand = seq_after(idx[0])
        return cand[n - 3] if n - 3 < len(cand) else idx[0]
    if k == 2:
        if n <= 4:
            return idx[(n - 1) % 2]
        # 寄位：取异类爻自下而上第 (n-4) 个。
        # 依卷七古格第一条（屯，巳时第六时→六三）与第十一条（蒙，辰时第五时→初六）互校而定。
        other = [i for i in range(6) if lines[i] != want]
        j = n - 5
        return other[j] if j < len(other) else idx[0]
    if n <= k:
        return idx[n - 1]
    cand = seq_after(idx[-1])
    return cand[n - k - 1] if n - k - 1 < len(cand) else idx[-1]


def houtian(gua_name, lines, yao_i):
    """后天卦：元堂爻阴阳互变，再内外卦互换。"""
    nl = list(lines)
    nl[yao_i] ^= 1
    # 元堂爻变后，内外卦互换（上卦与下卦对调，爻位随之 1↔4 2↔5 3↔6）
    hl = nl[3:6] + nl[0:3]
    name = LINES_GUA.get(tuple(hl))
    pos = yao_i - 3 if yao_i >= 3 else yao_i + 3
    return {'gua': name, 'lines': list(hl), 'yuandang': pos + 1, 'yuandang_name': yao_name(hl, pos)}


def show(r):
    if not r.get('ok'):
        print('排盘失败：', r.get('reason'))
        return
    print('四柱　', r['bazi'], '　', r['sex'], '命', '　生时', r.get('hour') or '未给')
    print('天数　', r['tian'], f"－{25 if r['tian'] >= 25 else 0} →" if r['tian'] >= 25 else '→', r['tian_rest'], '→', r['tian_gua'], r.get('tian_note', ''))
    print('地数　', r['di'], f"－{30 if r['di'] >= 30 else (20 if r['di'] >= 20 else 10)} →", r['di_rest'], '→', r['di_gua'], r.get('di_note', ''))
    print('上下　', ('天数卦在外居上' if r['tian_out'] else '天数卦在内居下'), f'上{r["up"]} 下{r["low"]}')
    draw = lambda ls: ' '.join('▬▬▬' if v else '▬ ▬' for v in ls[3:][::-1]) + ' ／ ' + ' '.join('▬▬▬' if v else '▬ ▬' for v in ls[:3][::-1])
    print('先天卦', r['gua'], draw(r['lines']), '（上卦／下卦，自上而下）')
    if 'yuandang' in r:
        print('元堂　', r['yuandang_name'], f'（第{r["yuandang"]}爻）')
        h = r['houtiang']
        print('后天卦', h['gua'], '元堂', h['yuandang_name'])


SELFTEST = [
    # (四柱, 性别, 生时, 期望先天卦, 期望元堂, 期望后天卦, 出处)
    (['甲寅', '甲戌', '己卯', '壬申'], '男', '申', '渐', '六四', None, '起例卷上·假令一'),
    (['庚午', '甲申', '丙午', '丁酉'], '男', '酉', None, None, None, '假令二（原书作阳数四十四、阴数二十八，与本取数法不合，存疑）'),
    (['乙亥', '乙酉', '戊寅', '庚申'], '男', '申', '讼', '初六', None, '假令三'),
    (['丙寅', '庚子', '丙子', '己亥'], '男', '亥', '剥', '上九', None, '假令四'),
    (['戊子', '甲子', '癸巳', '癸亥'], '男', '亥', '屯', None, None, '假令五'),
]


def selftest():
    ok = 0
    for bazi, sex, hour, gua, yd, ht, note in SELFTEST:
        r = cast(bazi, sex, hour)
        g = r.get('gua')
        y = r.get('yuandang_name')
        h = r.get('houtiang', {}).get('gua')
        good = (g == gua) and (yd is None or y == yd)
        ok += 1 if good else 0
        print(('PASS ' if good else 'FAIL '), note, '| 得', g, y, '后天', h,
              '| 期望', gua, yd, ht)
    print(f'通过 {ok}/{len(SELFTEST)}')
    # 后天卦算法校验：《河洛真数》起例卷中「卦爻变例」原文
    for gua, i, want_gua, want_yao in [('乾', 0, '小畜', '六四'), ('乾', 1, '大有', '六五'),
                                       ('乾', 2, '夬', '上六'), ('乾', 3, '姤', '初六'),
                                       ('乾', 4, '同人', '六二'), ('乾', 5, '履', '六三')]:
        h = houtian(gua, GUA_LINES[gua], i)
        print(('PASS ' if h['gua'] == want_gua and h['yuandang_name'] == want_yao else 'FAIL '),
              f'{gua}{yao_name(GUA_LINES[gua], i)} → 后天 {h["gua"]} {h["yuandang_name"]}',
              '（原文', want_gua, want_yao, '）')
    # 乾坤元堂专式：卷七古格二十二条中乾坤四例，图上「元」位为原书自定
    ok = 0
    for gua, sex, hour, pos, note in QK_EVIDENCE:
        got = qiankun_pos(gua, hour, sex)
        ok += 1 if got == pos else 0
        print(('PASS ' if got == pos else 'FAIL '),
              f'{sex}得{gua}，{hour}时 → 元堂第 {got} 爻（书上第 {pos} 爻）', note)
    print(f'乾坤专式 {ok}/{len(QK_EVIDENCE)}')
    # 乙说八处锚点：子卯、午酉 × 四卦，原文明给爻位
    ok = n = 0
    for (gua, sex), anc in QK_ANCHOR.items():
        for hour, want in anc.items():
            got = qiankun_pos(gua, hour, sex)
            n += 1
            ok += 1 if got == want else 0
            if got != want:
                print(f'  锚点不合：{sex}得{gua} {hour}时 → 第{got}爻（原文第{want}爻）')
    print(f'乙说锚点 {ok}/{n}（四卦×子卯午酉十六处，仅男乾午酉一联不合，判原文讹）')
    # 逐步走与取位须一致
    same = all(qiankun_pos(g, h, s) == qiankun_path(g, s)[i]
               for g, s in QK_DIR for i, h in enumerate(YANG_HOURS + YIN_HOURS))
    print('PASS  path 与 pos 逐时一致' if same else 'FAIL  path 与 pos 不一致')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('bazi', nargs='*')
    ap.add_argument('--sex', default='男')
    ap.add_argument('--hour', default=None)
    ap.add_argument('--yuan', default='上', choices=['上', '中', '下'])
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        selftest()
    else:
        show(cast(a.bazi, a.sex, a.hour, a.yuan))
