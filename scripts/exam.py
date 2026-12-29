"""考试。由另一个没有参与开发的 AI 助手在冻结之后跑，亚特兰大只跑一次（2026-12-29 已经跑过）。

    python scripts/exam.py traffic                         亚特兰大：标准答案、抽样、四种办法、绿灯开始时刻
    python scripts/exam.py questions 题目.jsonl [--limit 10] [--minutes 8]   大模型和规则各答一遍（要先拿大模型的锁，断了能续）
    python scripts/exam.py score 答案.jsonl                 给 questions 的结果打分（开发题用；封存题用更严的 score_sealed.py）
    python scripts/exam.py explain [--limit 10]            让大模型给亚特兰大的卡片写说明，程序核对（要拿锁）
    python scripts/exam.py tamper                          故意写错 20 个数字，看核对程序拦下几个
    python scripts/exam.py check-texts 文件.jsonl            核对考官自己写的错误说明

显卡被别的程序占着的时候，questions 和 explain 后面加 --cpu，让模型在处理器上跑，会快很多。
加 --rehearsal 就是彩排：只读 tests/make_fixture.py 造的假数据，结果写到 data/work/，不碰亚特兰大。
"""
import json
import random
import re
import subprocess
import sys

import numpy as np
import pandas as pd

from common import PEACH_CSV, PEACH_SIG, RESULTS, ROOT, read, save
from checkup import cards, cycles, experiment, load, route, sample, signals, words
from checkup import config as C

TAG = 'frozen-before-exam'
FROZEN = ['checkup', 'scripts', 'mcp_server.py', 'docs/design.md']
RULE = experiment.RULES[0]


def frozen_state():
    """记下考试时用的是哪一版，规则有没有被动过。"""
    def git(*a):
        return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    tag = git('rev-parse', f'{TAG}^{{commit}}')
    changed = git('diff', '--name-only', TAG, '--', *FROZEN).stdout.split() if tag.returncode == 0 else None
    return {'frozen_commit': tag.stdout.strip() if tag.returncode == 0 else None,
            'head': git('rev-parse', 'HEAD').stdout.strip(), 'changed_since_frozen': changed}


def judge_result(res):
    """按 docs/design.md 写死的及格线下结论。"""
    a, b = res[RULE], res[experiment.RULES[1]]
    x, y = a['all'], b['all']

    def ok(t):
        return t['wrong_share'] is not None and t['wrong_share'] <= C.PASS_LINE \
            and t['wrong_short'] <= C.PASS_LINE * t['said_short']
    out = {'pass_line': C.PASS_LINE,
           'cycle_rule_passes': ok(x), 'cycle_rule_never_spoke': x['wrong_share'] is None,
           'rates_over_line': [r for r, t in a['by_rate'].items() if (t['wrong_share'] or 0) > C.PASS_LINE],
           'simple_rule_passes': ok(y)}
    if ok(y) and y['spoke_share'] > x['spoke_share']:
        out['recommend'] = f'满 {C.LEAST_CARS} 辆才说（说错没有超线，开口更多）'
    elif ok(x):
        out['recommend'] = '按周期算'
    else:
        out['recommend'] = '两种都不推荐'
    return out


def traffic(csv, sig_dir, out, prefix):
    if (out / f'{prefix}report.json').exists():
        sys.exit('已经考过了。亚特兰大只能跑一次，结果在 ' + str(out / f'{prefix}report.json'))
    state = frozen_state()
    if state['changed_since_frozen']:
        sys.exit('冻结之后规则被改过，不能算正式成绩：' + '、'.join(state['changed_since_frozen']))
    d = load.read_tracks(csv, 'peachtree')
    vis = load.visible_length(d, 'peachtree')
    p = load.passes(d, 'peachtree')
    sig, notes = signals.peachtree(sig_dir, p)
    units = cycles.build_units(p, sig, 'peachtree', vis)
    ok = [u for u in units if u['status'] == 'ok']
    print('能判断的方向和时段：', len(ok))
    draws = sample.draw_table(units)
    res = experiment.summarise(draws)
    draws.round(2).to_csv(out / f'{prefix}draws.csv', index=False, lineterminator='\n')
    save(out / f'{prefix}units.json', experiment.describe(units))
    save(out / f'{prefix}sampling.json', res)
    save(out / f'{prefix}cars_needed.json', {u['id']: {'truth': u['truth'], 'all_cars': u['n_cars'],
                                                       'curve': experiment.cars_needed(u)} for u in ok})
    save(out / ('cards_peachtree.json'), cards.build(units))
    truths = [u['truth'] for u in ok]
    rep = {**state, 'units': len(ok), 'truth_count': {t: truths.count(t) for t in ('short', 'spare', 'unsure')},
           'verdict': judge_result(res), 'methods': {k: v['all'] for k, v in res.items()},
           'range95': {k: v.get('range95') for k, v in res.items()},
           'cycle_rule_by_rate': res[RULE]['by_rate'], 'green_start': experiment.green_starts(units),
           'left_turn_uses': notes, 'visible_ft': vis}
    save(out / f'{prefix}report.json', rep)
    print(json.dumps({k: rep[k] for k in ('units', 'truth_count', 'verdict', 'methods')}, ensure_ascii=False, indent=1))


# ---------- 听懂问题 ----------

SAME = {
    'tool': {'check_junction': ('查路口', 'check', 'check_junction'), 'explain_reason': ('看原因', 'why', 'explain_reason', 'explain'),
             'write_checkup': ('写体检单', 'sheet', 'write_checkup', 'report')},
    'direction': {'NB': ('nb', '北向', '往北', 'north', 'northbound'), 'SB': ('sb', '南向', '往南', 'south', 'southbound'),
                  'EB': ('eb', '东向', '往东', 'east', 'eastbound'), 'WB': ('wb', '西向', '往西', 'west', 'westbound')},
}
ACTION = {'answer': 'answer', '回答': 'answer', 'ask': 'ask', '反问': 'ask', 'decline': 'decline', '不做': 'decline',
          '拒绝': 'decline', 'refuse': 'decline'}


def tidy(row):
    """把标准答案里不同的写法统一成本工具的编号。认不出来的原样留下，让考官看见。"""
    out = {}
    for k in ('tool', 'junction', 'period', 'direction', 'action'):
        v = row.get(k)
        if v is None or str(v).strip().lower() in ('', 'none', 'null', '无', 'na', 'n/a', '-'):
            out[k] = None
            continue
        t = str(v).strip()
        if k == 'action':
            out[k] = ACTION.get(t.lower(), t)
        elif k == 'junction':
            ids = {j for c in C.CITIES.values() for j in c['junctions']}
            got = t.upper() if t.upper() in ids else route.find_junction(t if not re.fullmatch(r'\d+', t) else t + ' 街')
            out[k] = got if got not in (None, 'unknown') else t
        elif k == 'period':
            j = out.get('junction')
            got = route.find_period(t, route.city_of(j) if j else None)
            out[k] = got if got not in (None, 'unknown') else t
        else:
            low = t.lower()
            out[k] = next((c for c, names in SAME[k].items() if low in names or low == c.lower()), None) or (
                route.find_direction(t) if k == 'direction' else None) or t
    return out


def same(got, gold):
    """动作要对；该回答的题，工具、路口、时段也要对；标准答案写了方向的，方向也要对。"""
    if got['action'] != gold['action']:
        return False
    if gold['action'] != 'answer':
        return True
    return all(got[k] == gold[k] for k in ('tool', 'junction', 'period')) and (
        gold['direction'] is None or got['direction'] == gold['direction'])


def score(answers, key):
    gold = {str(r['id']): tidy(r) for r in map(json.loads, filter(str.strip, open(key, encoding='utf-8-sig')))}
    rows = [r for r in (json.loads(x) for x in open(answers, encoding='utf-8') if x.strip()) if str(r['id']) in gold]
    out = {'n': len(gold), 'answered': len(rows)}
    miss = []
    for who in ('rules', 'model_only', 'model_checked'):
        good = [r['id'] for r in rows if same(r[who], gold[str(r['id'])])]
        by = {}
        for r in rows:
            a = gold[str(r['id'])]['action']
            by.setdefault(a, [0, 0])
            by[a][1] += 1
            by[a][0] += r['id'] in good
        out[who] = {'right': len(good), 'share': round(len(good) / len(gold), 4), 'by_action': by}
        miss += [{'id': r['id'], 'who': who, 'question': r['question'], 'got': {k: r[who][k] for k in gold[str(r['id'])]},
                  'want': gold[str(r['id'])]} for r in rows if r['id'] not in good]
    out['recommend'] = '大模型加程序核对' if out['model_checked']['right'] > out['rules']['right'] else '关键词规则'
    out['missed'] = miss
    return out


# ---------- 数字核对 ----------

HAN = '零一二三四五六七八九十'


def tamper(all_cards, n=20, seed=4):
    """拿正确的说明，每次只改坏一个数，六种改法轮着来。返回每条是不是被拦下。"""
    rng = random.Random(seed)
    pool = [c for c in all_cards if 'K' in c and c['n_cars'] > 0 and c['share'] in (0.05, 0.1, 0.2, 0.3)]
    rows, k = [], 0
    while len(rows) < n:
        c = rng.choice(pool)
        text = words.template(c)
        body = text.index('一共')
        spots = [m for m in re.finditer(r'\d+', text) if m.start() >= body]
        m = rng.choice(spots)
        v = int(m.group())
        how = ('加一', '减一', '多写一位', '写成中文数字', '换成另一个数', '多加一句带数字的话')[k % 6]
        k += 1
        if how == '多加一句带数字的话':
            bad = text + f'大约能少等 {rng.randint(3, 30)} 秒。'
        else:
            other = [int(s.group()) for s in spots if int(s.group()) != v]
            new = {'加一': str(v + 1), '减一': str(max(0, v - 1)), '多写一位': f'{v}{rng.randint(0, 9)}',
                   '写成中文数字': HAN[min(v + 1, 10)], '换成另一个数': str(rng.choice(other)) if other else str(v + 2)}[how]
            bad = text[:m.start()] + new + text[m.end():]
        if bad == text:
            continue
        rows.append({'unit': c['id'], 'share': c['share'], 'how': how, 'text': bad, 'problems': words.check(bad, c)})
    return {'n': n, 'blocked': sum(bool(r['problems']) for r in rows),
            'right_texts_wrongly_blocked': sum(bool(words.check(words.template(c), c)) for c in all_cards if 'K' in c),
            'rows': rows}


def check_texts(path, all_cards):
    """考官自己写的说明。每行：period、junction、direction、move、share、text。"""
    idx = {(c['period'], c['junction'], c['direction'], c['move'], c['share']): c for c in all_cards}
    rows = []
    for r in map(json.loads, filter(str.strip, open(path, encoding='utf-8-sig'))):
        c = idx[(r['period'], r['junction'], r['direction'], r['move'], float(r['share']))]
        rows.append({**r, 'problems': words.check(r['text'], c)})
    return {'n': len(rows), 'blocked': sum(bool(r['problems']) for r in rows), 'rows': rows}


def main(a):
    rehearsal = '--rehearsal' in a
    a = [x for x in a if x != '--rehearsal']
    limit = int(a[a.index('--limit') + 1]) if '--limit' in a else None
    minutes = float(a[a.index('--minutes') + 1]) if '--minutes' in a else 8.0
    out = ROOT / 'data' / 'work' if rehearsal else RESULTS
    out.mkdir(parents=True, exist_ok=True)
    prefix = 'exam_peachtree_'
    what = a[0] if a else ''
    f = out / 'cards_peachtree.json'
    if '--cpu' in a:
        from checkup import llm
        llm.on_processor()
    if what == 'traffic':
        csv, sig = PEACH_CSV, PEACH_SIG
        if rehearsal:
            sys.path.insert(0, str(ROOT / 'tests'))
            from make_fixture import make
            csv, sig = make(out / 'fixture')
        traffic(csv, sig, out, prefix)
    elif what == 'questions':
        import ask_run
        ask_run.main(a[1], out / 'exam_questions.jsonl', limit, minutes)
    elif what == 'score':
        r = score(out / 'exam_questions.jsonl', a[1])
        save(out / 'exam_questions_score.json', r)
        print(json.dumps({k: r[k] for k in r if k != 'missed'}, ensure_ascii=False, indent=1))
    elif what == 'explain':
        import explain_run
        explain_run.main('peachtree', out / 'exam_explain.jsonl', limit, minutes)
    elif what in ('tamper', 'check-texts'):
        c = read(f) if f.exists() else read(RESULTS / 'cards_lankershim.json')
        r = tamper(c) if what == 'tamper' else check_texts(a[1], c)
        save(out / f"exam_{what.replace('-', '_')}.json", r)
        print({k: r[k] for k in r if k != 'rows'})
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
