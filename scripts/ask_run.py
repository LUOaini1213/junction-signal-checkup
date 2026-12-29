"""让本机大模型和关键词规则各答一遍题，逐条落盘，断了能接着跑。

    python scripts/ask_run.py 题目.jsonl 结果.jsonl [--limit 10] [--minutes 8] [--cpu]

题目每行一个 JSON，要有 id 和 question。结果每行：规则的答案、模型的答案、模型加程序核对的答案。
要先拿大模型的锁（见 README）。
"""
import json
import sys
import time

import common  # noqa: F401
from checkup import llm, route


def main(src, dst, limit=None, minutes=8.0):
    start = time.time()
    qs = [json.loads(x) for x in open(src, encoding='utf-8-sig') if x.strip()]
    try:
        done = {json.loads(x)['id'] for x in open(dst, encoding='utf-8') if x.strip()}
    except FileNotFoundError:
        done = set()
    left = [q for q in qs if q['id'] not in done][:limit]
    if left:
        llm.warm(route.PROMPT)
    for i, q in enumerate(left):
        if time.time() - start > minutes * 60:
            left = left[:i]
            break
        t = time.time()
        plain, checked, raw = route.by_model(q['question'], llm.call)
        row = {'id': q['id'], 'question': q['question'], 'rules': route.by_rules(q['question']),
               'model_only': plain, 'model_checked': checked, 'model_raw': raw, 'seconds': round(time.time() - t, 1)}
        with open(dst, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
        print(q['id'], checked['action'], checked['tool'], checked['junction'], checked['period'], checked['direction'],
              row['seconds'], flush=True)
    print('还剩', len(qs) - len(done) - len(left), '题')


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--cpu' in a:
        llm.on_processor()
    n = int(a[a.index('--limit') + 1]) if '--limit' in a else None
    m = float(a[a.index('--minutes') + 1]) if '--minutes' in a else 8.0
    main(a[0], a[1], n, m)
