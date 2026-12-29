"""考完以后做的补充检查，都不算进考试成绩。结果存进 results/after_exam.json。不需要大模型，也不需要原始数据。

1. 用仓库里的小表把考试重算一遍，看和存下来的成绩是不是一样。
2. 看过封存的题以后改了听问题的规则，用存下来的大模型填的表再算一次分（看过考题之后，不能当成绩）。
"""
import json

import pandas as pd

import exam
import score_sealed
from common import DERIVED, RESULTS, ROOT, read, save
from checkup import cycles, experiment, route

Q = ROOT / 'data' / 'questions'


def again(rows):
    """用现在的规则重新回答存下来的题。大模型填的表照旧，不重新问模型。"""
    return [{**r, 'rules': route.by_rules(r['question']), 'model_checked': route.checked(r['question'], r['model_raw'])} for r in rows]


def peachtree_units():
    p, s = (pd.read_csv(DERIVED / f'peachtree_{x}.csv') for x in ('passes', 'signals'))
    return cycles.build_units(p, s, 'peachtree', read(DERIVED / 'peachtree_meta.json')['visible_ft'])


def main():
    same = json.loads(json.dumps(experiment.describe(peachtree_units()))) == read(RESULTS / 'exam_peachtree_units.json')
    d = pd.read_csv(RESULTS / 'exam_peachtree_draws.csv')
    same_draws = json.loads(json.dumps(experiment.summarise(d))) == read(RESULTS / 'exam_peachtree_sampling.json')
    sealed = score_sealed.score(again(score_sealed.load(RESULTS / 'exam_questions.jsonl')), score_sealed.load(score_sealed.KEY))
    dev = {'n': 0, 'rules': 0, 'model_checked': 0}
    for k in ('gemma', 'hand'):
        f = ROOT / 'data' / 'work' / f'again_{k}.jsonl'
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in again(score_sealed.load(RESULTS / f'dev_answers_{k}.jsonl'))) + '\n',
                     encoding='utf-8')
        s = exam.score(f, Q / f'dev_{k}.jsonl')
        for w in dev:
            dev[w] += s[w] if w == 'n' else s[w]['right']
    out = {'labels_reproduced': same, 'summary_reproduced_from_draws': same_draws,
           'sealed_after_looking': {'n': sealed['n'], **{w: {k: sealed[w][k] for k in ('right', 'half', 'wrong_place', 'by_group')}
                                                         for w in ('rules', 'model_checked')}},
           'dev_after_looking': dev}
    save(RESULTS / 'after_exam.json', out)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    for m in sealed['missed']:
        if m['who'] != 'model_only':
            print(m['id'], m['who'], m['mark'], m['question'], m['got'])


if __name__ == '__main__':
    main()
