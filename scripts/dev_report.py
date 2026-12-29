"""整理开发阶段大模型的结果：题目得分、说明通过几条、网页要放的录好问答。不调用大模型。

两批开发题：dev_gemma.jsonl 由另一个本机模型写，dev_hand.jsonl 由 AI 助手写。
改关键词规则和提示词的时候都看过，所以都不能当成绩。
"""
import json

import exam
from common import RESULTS, ROOT, save
from checkup import tools, words

Q = ROOT / 'data' / 'questions'
SETS = {'gemma': 'gemma3:4b 写的', 'hand': 'AI 助手写的'}


def lines(f):
    return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()]


def short(s):
    return {'n': s['n'], **{w: s[w]['right'] for w in ('rules', 'model_only', 'model_checked')}}


def main():
    out, answers = {}, []
    for k in SETS:
        s = exam.score(RESULTS / f'dev_answers_{k}.jsonl', Q / f'dev_{k}.jsonl')
        out[k] = {**short(s), 'missed': s['missed']}
        answers += lines(RESULTS / f'dev_answers_{k}.jsonl')
        print(k, short(s))
        for m in s['missed']:
            if m['who'] != 'model_only':
                print('   ', m['who'], m['question'], m['got'], '应为', m['want'])
    out['hand_first_prompt'] = short(exam.score(RESULTS / 'dev_answers_hand_prompt1.jsonl', Q / 'dev_hand.jsonl'))
    out['gemma_first_round'] = short(exam.score(RESULTS / 'dev_answers_gemma_round1.jsonl', Q / 'dev_gemma.jsonl'))
    out['total'] = {w: sum(out[k][w] for k in SETS) for w in ('n', 'rules', 'model_only', 'model_checked')}
    save(RESULTS / 'dev_questions_score.json', out)

    rows = lines(RESULTS / 'explain_dev.jsonl')
    n = sum(r['by'] == 'model' for r in rows)
    save(RESULTS / 'explain_dev_summary.json', {'n': len(rows), 'model': n, 'template': len(rows) - n,
                                                'why': [r['problems'][:-1] for r in rows if r['by'] != 'model']})
    said, qa, seen = {r['id']: r for r in rows}, {'answer': [], 'ask': [], 'decline': []}, set()
    for r in sorted(answers, key=lambda r: not r['id'].startswith('hand')):
        a, w = r['model_checked'], r['model_raw']
        how = f"大模型填的表：想做什么 {w['intent']}，路口 {w['junction']}，时段 {w['period']}，方向 {w['direction']}。"
        if a['action'] == 'ask' and (a['junction'] is None and w['junction'] not in ('none', 'unknown')
                                     or a['period'] is None and w['period'] not in ('none', 'unknown')):
            how += '原话没说的路口或时段，模型自己补了一个，程序把它去掉再反问。'
        if a['action'] != 'answer':
            qa[a['action']].append({'question': r['question'], 'answer': a['say'], 'how': how})
            continue
        if a['tool'] == 'write_checkup' or a['junction'][0] != 'L':
            continue                                   # 体检单是一张表，放不进一行；亚特兰大还没考
        c = tools._find(a['junction'], a['period'], a['direction'], 0.2)[1][0]
        t = said.get(f"{c['id']}|0.2")
        if t and c['id'] not in seen:
            seen.add(c['id'])
            full = words.with_place(c, t['text'])
            added = '，方向由程序补在前面' if full != t['text'] else ''
            who = f'说明由大模型写{added}，数字全部核对通过。' if t['by'] == 'model' else '大模型写的说明没通过核对，换成了固定模板。'
            qa['answer'].append((c['verdict'], {
                'question': r['question'], 'answer': full,
                'how': how + f"程序核对后用的工具：{tools.NAMES[a['tool']]}，假设 20% 的车开着导航。" + who}))
    # 每种结论先各挑一条，别全是同一种
    first = [next((x for v, x in qa['answer'] if v == k), None) for k in ('short', 'spare', 'few', 'unsure')]
    first = [x for x in first if x]
    first += [x for _, x in qa['answer'] if x not in first]
    pick = first[:4] + qa['ask'][:1] + qa['decline'][:1]
    save(RESULTS / 'qa_examples.json', pick)
    print('说明', len(rows), '条，一次通过', n, '；网页问答', len(pick), '条；', out['total'], out['hand_first_prompt'])


if __name__ == '__main__':
    main()
