"""写开发用的题。先随机定好标准答案，再让另一个本机模型（gemma3:4b）用自己的话把问题说出来。

它没有见过关键词规则。写完由 AI 助手逐条看过，意思跑偏的在 dev_fix.json 里改正或删掉。
这些题只用来开发，和封存的考题无关。逐条落盘，断了能接着跑。
"""
import json
import random
import time

from common import ROOT
from checkup import llm

OUT = ROOT / 'data' / 'questions' / 'dev_raw.jsonl'
J = {'L1': '101 公路出口那个路口', 'L2': '环球影城路路口', 'L3': '主街路口', 'L4': '詹姆斯斯图尔特街路口',
     'P10': '第 10 街路口', 'P11': '第 11 街路口', 'P12': '第 12 街路口', 'P14': '第 14 街路口'}
P = {'L-0828': ['早上八点半左右', '08:28 到 08:45 那段'], 'L-0845': ['早上快九点那会儿，八点五十左右', '08:45 到 09:00 那段'],
     'P-1245': ['中午', '12:45 到 13:00'], 'P-1600': ['下午四点', '16:00 到 16:15']}
D = {'NB': '往北开的车', 'SB': '往南开的车', None: None}
WANT = {'check_junction': '想知道绿灯够不够用', 'explain_reason': '想知道为什么得出这个结论、依据是什么',
        'write_checkup': '想要一份体检单或者报告'}
DECLINE = ['想让系统直接把绿灯改长五秒', '想知道加了绿灯以后每辆车能少等多少秒', '想调换左转和直行谁先放行',
           '想知道明天这条路堵不堵', '想问第 13 街路口中午绿灯够不够', '想问第 11 街路口晚上九点绿灯够不够',
           '想让系统做一次仿真看看效果', '想问这个路口附近哪里能停车']
TONE = ['说得很随便，像发微信', '说得简短，不超过十五个字', '说得客气一点', '带一点抱怨的口气', '像开会时问同事']


def plan():
    rng = random.Random(7)
    rows = []
    for i in range(24):
        j = rng.choice(list(J))
        p = rng.choice([x for x in P if x[0] == j[0]])
        tool = list(WANT)[i % 3]
        d = rng.choice(['NB', 'SB', None])
        rows.append(dict(tool=tool, junction=j, period=p, direction=d, action='answer'))
    for i in range(12):
        j = rng.choice(list(J))
        p = rng.choice([x for x in P if x[0] == j[0]])
        miss = i % 3
        rows.append(dict(tool=list(WANT)[i % 3], junction=None if miss in (0, 2) else j,
                         period=None if miss in (1, 2) else p, direction=rng.choice(['NB', 'SB', None]), action='ask'))
    rows += [dict(tool=None, junction=None, period=None, direction=None, action='decline', topic=x) for x in DECLINE]
    for i, r in enumerate(rows):
        r['id'], r['tone'] = f'dev-{i + 1:02d}', rng.choice(TONE)
        r['when'] = rng.choice(P[r['period']]) if r['period'] else None
    return rows


def prompt(r):
    if r['action'] == 'decline':
        body = r['topic']
    else:
        body = WANT[r['tool']]
        body += f"；说的是：{J[r['junction']]}" if r['junction'] else '；故意不说是哪个路口'
        body += f"；时间：{r['when']}" if r['when'] else '；故意不提任何时间'
        if r['direction']:
            body += f"；只关心{D[r['direction']]}"
    return (f'你是城市里管红绿灯的工程师，正在问一个查红绿灯配时的助手。请用中文写一句话的提问。\n'
            f'要表达的意思：{body}\n口气：{r["tone"]}\n'
            '要求：意思不能变，提到的路口和时间要写出来，没提到的不要自己加；换自己的说法。只写这一句。\n')


def main(minutes=8.0):
    start = time.time()
    done = {json.loads(x)['id'] for x in OUT.read_text(encoding='utf-8').splitlines()} if OUT.exists() else set()
    for r in plan():
        if r['id'] in done:
            continue
        if time.time() - start > minutes * 60:
            print('到时间了，下次接着写')
            break
        q = llm.call(prompt(r), model='gemma3:4b', limit=60).strip().splitlines()[0].strip(' "“”')
        row = {'id': r['id'], 'question': q, **{k: r[k] for k in ('tool', 'junction', 'period', 'direction', 'action')}}
        with OUT.open('a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
        print(row, flush=True)


if __name__ == '__main__':
    main()
