#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""河洛合璧·成长档案

记录每一次排盘与事后应验，按月统计、按判据归科，反哺本包的可靠性评估。

子命令：
  record    登记一案（排盘结论 + 断语 + 置信）
  feedback  回填应验（hit / miss / part / unknown）
  list      列出档案
  show      查看单案
  stats     统计（按卦、按爻位、按判据来源、按置信档）
  report    生成 Markdown 报告
  export    导出 JSON
"""
import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = os.path.join(BASE, 'data', 'growth.jsonl')

FIELDS = ['id', 'ts', 'bazi', 'sex', 'hour', 'gua', 'yuandang', 'houtian',
          'judgement', 'basis', 'confidence', 'verdict', 'feedback', 'note']


def load():
    if not os.path.exists(STORE):
        return []
    out = []
    with open(STORE, encoding='utf-8') as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                out.append(json.loads(ln))
    return out


def save(rows):
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    with open(STORE, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')


def cmd_record(a):
    rows = load()
    nid = (max([r.get('id', 0) for r in rows]) + 1) if rows else 1
    rec = {
        'id': nid,
        'ts': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'bazi': a.bazi, 'sex': a.sex, 'hour': a.hour,
        'gua': a.gua, 'yuandang': a.yuandang, 'houtian': a.houtian,
        'judgement': a.judgement, 'basis': a.basis,
        'confidence': a.confidence, 'verdict': 'pending',
        'feedback': '', 'note': a.note or '',
    }
    rows.append(rec)
    save(rows)
    print(f'已登记 #{nid}：{a.bazi} {a.gua}{a.yuandang or ""}')


def cmd_feedback(a):
    rows = load()
    hit = 0
    for r in rows:
        if r['id'] == a.id:
            r['verdict'] = a.verdict
            r['feedback'] = a.text or ''
            r['ts_feedback'] = datetime.now().strftime('%Y-%m-%d %H:%M')
            hit = 1
    if not hit:
        print(f'未找到 #{a.id}')
        return
    save(rows)
    print(f'#{a.id} 回填为 {a.verdict}')


def cmd_list(a):
    rows = load()
    if a.verdict:
        rows = [r for r in rows if r['verdict'] == a.verdict]
    for r in rows[:a.limit]:
        print(f"#{r['id']:<3} {r['ts'][:10]} {r['bazi']:<20} {r.get('gua','')}{r.get('yuandang','') or '':<4} "
              f"{r['verdict']:<8} {r.get('judgement','')[:28]}")
    print(f'共 {len(rows)} 条')
    if a.pending:
        p = sum(1 for r in rows if r['verdict'] == 'pending')
        print(f'待应验 {p} 条')


def cmd_show(a):
    for r in load():
        if r['id'] == a.id:
            for k in FIELDS + ['ts_feedback']:
                if k in r:
                    print(f'{k:>12}: {r[k]}')
            return
    print('未找到')


def cmd_stats(a):
    rows = load()
    if not rows:
        print('档案为空')
        return
    print('总案数', len(rows))
    print('应验分布', dict(Counter(r['verdict'] for r in rows)))
    done = [r for r in rows if r['verdict'] in ('hit', 'part', 'miss')]
    if done:
        h = sum(1 for r in done if r['verdict'] == 'hit')
        p = sum(1 for r in done if r['verdict'] == 'part')
        score = (h + 0.5 * p) / len(done)
        print(f'命中率（hit=1 part=0.5）{score:.1%}  n={len(done)}')
        print('按置信档：')
        for c in ('高', '中', '低'):
            sub = [r for r in done if r.get('confidence') == c]
            if sub:
                hh = sum(1 for r in sub if r['verdict'] == 'hit')
                pp = sum(1 for r in sub if r['verdict'] == 'part')
                print(f'  {c}  {len(sub)} 案  {(hh + 0.5 * pp) / len(sub):.1%}')
        print('按卦：', dict(Counter(r.get('gua') for r in done).most_common(10)))
        print('按判据来源：', dict(Counter(r.get('basis') for r in done).most_common(10)))


def cmd_report(a):
    rows = load()
    lines = ['# 河洛合璧·成长档案报告', '', f'生成时间：{datetime.now():%Y-%m-%d %H:%M}', '']
    lines.append(f'- 总案数：{len(rows)}')
    lines.append(f"- 待应验：{sum(1 for r in rows if r['verdict'] == 'pending')}")
    done = [r for r in rows if r['verdict'] in ('hit', 'part', 'miss')]
    if done:
        h = sum(1 for r in done if r['verdict'] == 'hit')
        p = sum(1 for r in done if r['verdict'] == 'part')
        lines.append(f'- 命中率：{(h + 0.5 * p) / len(done):.1%}（n={len(done)}）')
    lines += ['', '| # | 日期 | 四柱 | 卦·元堂 | 判语 | 置信 | 应验 |', '|---|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f"| {r['id']} | {r['ts'][:10]} | {r.get('bazi','')} | "
                     f"{r.get('gua','')}{r.get('yuandang','') or ''} | "
                     f"{(r.get('judgement','') or '')[:24]} | {r.get('confidence','')} | {r['verdict']} |")
    txt = '\n'.join(lines)
    out = a.out or os.path.join(BASE, 'data', 'growth_report.md')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(txt + '\n')
    print('已写出', out)
    print(txt)


def cmd_export(a):
    rows = load()
    out = a.out or os.path.join(BASE, 'data', 'growth_export.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print('已导出', out, len(rows), '条')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd')

    p = sub.add_parser('record'); p.set_defaults(fn=cmd_record)
    p.add_argument('bazi'); p.add_argument('--sex', default='男'); p.add_argument('--hour', default='')
    p.add_argument('--gua', default=''); p.add_argument('--yuandang', default='')
    p.add_argument('--houtian', default=''); p.add_argument('--judgement', default='')
    p.add_argument('--basis', default=''); p.add_argument('--confidence', default='中', choices=['高', '中', '低'])
    p.add_argument('--note', default='')

    p = sub.add_parser('feedback'); p.set_defaults(fn=cmd_feedback)
    p.add_argument('id', type=int)
    p.add_argument('verdict', choices=['hit', 'part', 'miss', 'unknown'])
    p.add_argument('--text', default='')

    p = sub.add_parser('list'); p.set_defaults(fn=cmd_list)
    p.add_argument('--limit', type=int, default=30); p.add_argument('--verdict', default='')
    p.add_argument('--pending', action='store_true')

    p = sub.add_parser('show'); p.set_defaults(fn=cmd_show); p.add_argument('id', type=int)
    p = sub.add_parser('stats'); p.set_defaults(fn=cmd_stats)
    p = sub.add_parser('report'); p.set_defaults(fn=cmd_report); p.add_argument('--out', default='')
    p = sub.add_parser('export'); p.set_defaults(fn=cmd_export); p.add_argument('--out', default='')

    a = ap.parse_args()
    if not getattr(a, 'fn', None):
        ap.print_help()
        return
    a.fn(a)


if __name__ == '__main__':
    main()
