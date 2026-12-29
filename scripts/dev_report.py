"""整理开发阶段大模型的结果：题目得分、说明通过几条、网页要放的录好问答。不调用大模型。"""
import json

import exam
from common import RESULTS, ROOT, save
from checkup import tools

Q = ROOT / 'data' / 'questions'


def lines(f):
    return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines() if x.strip()]


def main():
    out = {}
    f = RESULTS / 'dev_answers.jsonl'
    if f.exists():
        out = exam.score(f, Q / 'dev.jsonl')
        save(RESULTS / 'dev_questions_score.json', out)
        print({k: v for k, v in out.items() if k != 'missed'})
    e = RESULTS / 'explain_dev.jsonl'
    if e.exists():
        rows = lines(e)
        n = sum(r['by'] == 'model' for r in rows)
        save(RESULTS / 'explain_dev_summary.json', {'n': len(rows), 'model': n, 'template': len(rows) - n,
                                                    'why': [r['problems'][:-1] for r in rows if r['by'] != 'model']})
        print('说明', len(rows), '条，一次通过', n)
        said = {r['id']: r for r in rows}
        qa = []
        for r in lines(f) if f.exists() else []:
            a = r['model_checked']
            how = f"大模型填的表：想做什么 {r['model_raw']['intent']}，路口 {r['model_raw']['junction']}，时段 {r['model_raw']['period']}，方向 {r['model_raw']['direction']}。"
            if a['action'] != 'answer':
                qa.append((a['action'], {'question': r['question'], 'answer': a['say'], 'how': how}))
                continue
            got = tools.TOOLS[a['tool']](a['junction'], a['period'], a['direction'], 0.2)
            if 'error' in got or a['tool'] == 'write_checkup':
                continue
            err, cs = tools._find(a['junction'], a['period'], a['direction'], 0.2)
            t = said.get(f"{cs[0]['id']}|0.2")
            if t:
                who = '说明由大模型写，数字全部核对通过。' if t['by'] == 'model' else '大模型写的说明没通过核对，换成了固定模板。'
                qa.append((t['by'], {'question': r['question'], 'answer': t['text'],
                                     'how': how + f"用的工具：{tools.NAMES[a['tool']]}，假设 20% 的车开着导航。" + who}))
        pick = []
        for kind, m in (('model', 3), ('template', 1), ('ask', 1), ('decline', 1)):
            pick += [x for k, x in qa if k == kind][:m]
        save(RESULTS / 'qa_examples.json', pick)
        print('网页问答', len(pick), '条')


if __name__ == '__main__':
    main()
