"""让本机大模型给一批卡片写说明，程序核对，逐条落盘。

    python scripts/explain_run.py 城市 结果.jsonl [--limit 10] [--minutes 8] [--cpu]
"""
import json
import sys
import time

from common import RESULTS, read
from checkup import llm


def chosen(city):
    """每个能判断的方向取两档：先是 20% 的车，再是全部车辆。"""
    cards = [c for c in read(RESULTS / f'cards_{city}.json') if 'K' in c and c['share'] in (0.2, 1.0)]
    return sorted(cards, key=lambda c: c['share'])


def main(city, dst, limit=None, minutes=8.0):
    start = time.time()
    try:
        done = {json.loads(x)['id'] for x in open(dst, encoding='utf-8') if x.strip()}
    except FileNotFoundError:
        done = set()
    todo = [c for c in chosen(city) if f"{c['id']}|{c['share']}" not in done]
    if todo:
        llm.warm(llm.SAY)
    n = 0
    for c in todo[:limit]:
        if time.time() - start > minutes * 60:
            break
        n += 1
        t = time.time()
        text, who, bad = llm.explain(c)
        with open(dst, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps({'id': f"{c['id']}|{c['share']}", 'by': who, 'text': text, 'problems': bad,
                                'seconds': round(time.time() - t, 1)}, ensure_ascii=False) + '\n')
        print(c['id'], c['share'], who, bad, flush=True)
    print('还剩', len(todo) - n, '条')


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--cpu' in a:
        llm.on_processor()
    n = int(a[a.index('--limit') + 1]) if '--limit' in a else None
    m = float(a[a.index('--minutes') + 1]) if '--minutes' in a else 8.0
    main(a[0], a[1], n, m)
