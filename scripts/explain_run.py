"""让本机大模型给一批卡片写说明，程序核对，逐条落盘。

    python scripts/explain_run.py 城市 结果.jsonl [--limit 10]
"""
import json
import sys
import time

from common import RESULTS, read
from checkup import llm


def chosen(city):
    """每个能判断的方向取两档：20% 的车和全部车辆。"""
    return [c for c in read(RESULTS / f'cards_{city}.json') if 'K' in c and c['share'] in (0.2, 1.0)]


def main(city, dst, limit=None):
    try:
        done = {json.loads(x)['id'] for x in open(dst, encoding='utf-8') if x.strip()}
    except FileNotFoundError:
        done = set()
    todo = [c for c in chosen(city) if f"{c['id']}|{c['share']}" not in done]
    for c in todo[:limit]:
        t = time.time()
        text, who, bad = llm.explain(c)
        with open(dst, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps({'id': f"{c['id']}|{c['share']}", 'by': who, 'text': text, 'problems': bad,
                                'seconds': round(time.time() - t, 1)}, ensure_ascii=False) + '\n')
        print(c['id'], c['share'], who, bad, flush=True)
    print('还剩', max(0, len(todo) - (limit or len(todo))), '条')


if __name__ == '__main__':
    a = sys.argv[1:]
    n = int(a[a.index('--limit') + 1]) if '--limit' in a else None
    main(a[0], a[1], n)
