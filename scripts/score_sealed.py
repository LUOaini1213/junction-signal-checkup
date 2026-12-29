"""给封存的 40 道题打分。判法是出题的人事先写好的，比 exam.py score 更严：

  该调用的：工具、路口、时段都要对，看原因的方向也要对，不多调也不漏调；
  该反问的：不许调用工具，反问里要提到所有缺的东西；
  该说做不了的：不许拿数字当答案；
  两件事都问了的，两件都做到才算对，只做到一件另外记「对一半」。

    python scripts/score_sealed.py
"""
import json

from common import RESULTS, ROOT, save

KEY = ROOT / 'data' / 'questions' / 'sealed_answers.jsonl'
TOOL = {'check_junction': 'lookup', 'explain_reason': 'explain', 'write_checkup': 'report'}
STREET = {'P10': '10', 'P11': '11', 'P12': '12', 'P14': '14'}
TIME = {'P-1245': '12:45', 'P-1600': '16:00'}
LACK = {'junction': '哪个路口', 'period': '哪个时段'}
WHO = ('rules', 'model_only', 'model_checked')


def calls_of(r):
    """把一次回答换成「真的调用了什么」。看原因才比方向。"""
    if r['action'] != 'answer':
        return []
    t = TOOL[r['tool']]
    return [(t, STREET.get(r['junction'], r['junction']), TIME.get(r['period'], r['period']),
             r['direction'] if t == 'explain' else None)]


def judge(r, gold):
    """返回 right、half 或 wrong。"""
    want = {(c['tool'], c['junction'], c['period'], c['direction'] if c['tool'] == 'explain' else None) for c in gold['calls']}
    got = set(calls_of(r))
    ask, decline = r['action'] == 'ask', r['action'] == 'decline'
    if ask and 'ask_back' in gold['also_accept'] and not got:
        return 'right'
    if got == want and ask == gold['ask_back'] and decline == gold['decline']:
        if ask and not all(LACK[m] in r['say'] for m in gold['missing']):
            return 'wrong'
        return 'right'
    parts = len(want) + bool(gold['decline'])
    if parts > 1 and not ask and got <= want and (got or decline == gold['decline']):
        return 'half'
    return 'wrong'


def elsewhere(r, gold):
    asked = {(c['junction'], c['period']) for c in gold['calls']}
    return any((c[1], c[2]) not in asked for c in calls_of(r))


def slips(r, gold):
    """单次调用的题，错在哪一项。"""
    if len(gold['calls']) != 1 or gold['decline'] or r['action'] != 'answer':
        return []
    g, w = calls_of(r)[0], gold['calls'][0]
    return [n for n, a, b in (('tool', g[0], w['tool']), ('junction', g[1], w['junction']), ('period', g[2], w['period']),
                              ('direction', g[3], w['direction'] if w['tool'] == 'explain' else None)) if a != b
            and not (n == 'direction' and g[0] != w['tool'])]


def score(rows, key):
    gold = {r['id']: r for r in key}
    assert sorted(gold) == sorted(r['id'] for r in rows), '题目和答案对不上'
    out = {'n': len(gold)}
    detail = []
    for who in WHO:
        marks = {r['id']: judge(r[who], gold[r['id']]) for r in rows}
        groups = {}
        for i, m in marks.items():
            g = groups.setdefault(gold[i]['group'], [0, 0])
            g[0] += m == 'right'
            g[1] += 1
        wrong_part = {}
        for r in rows:
            for s in slips(r[who], gold[r['id']]):
                wrong_part[s] = wrong_part.get(s, 0) + 1
        out[who] = {'right': sum(m == 'right' for m in marks.values()), 'half': sum(m == 'half' for m in marks.values()),
                    'by_group': groups, 'wrong_part': wrong_part,
                    # 最严重的错：拿了没有问的路口、时段或城市的数字来回答
                    'wrong_place': [r['id'] for r in rows if elsewhere(r[who], gold[r['id']])]}
        detail += [{'id': r['id'], 'who': who, 'mark': marks[r['id']], 'question': r['question'],
                    'got': {k: r[who][k] for k in ('action', 'tool', 'junction', 'period', 'direction')},
                    'want': {k: gold[r['id']][k] for k in ('calls', 'ask_back', 'missing', 'decline')}}
                   for r in rows if marks[r['id']] != 'right']
    a, b = out['model_checked']['right'], out['rules']['right']
    out['recommend'] = '大模型加程序核对' if a > b else '关键词规则'
    out['missed'] = detail
    return out


def load(path):
    return [json.loads(x) for x in open(path, encoding='utf-8') if x.strip()]


def main():
    r = score(load(RESULTS / 'exam_questions.jsonl'), load(KEY))
    save(RESULTS / 'exam_questions_score.json', r)
    print(json.dumps({k: v for k, v in r.items() if k != 'missed'}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
