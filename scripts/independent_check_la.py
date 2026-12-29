"""洛杉矶的核对程序，也是另写的，不引用 checkup/ 里的代码：自己从官方绿灯时长报告重建变灯时刻，再算 18 个标准答案。

重建时每个路口只用「看得到排队」的方向来对钟（开发时用的是所有方向），所以有的路口整体早晚会差一两秒，正好看看标准答案稳不稳。
需要原始数据，约 40 秒。结果存进 results/independent_check_la.json。
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'data' / 'raw' / 'lankershim'
REPORT = RAW / 'lankershim-boulevard-signal-timing' / 'signal-timing' / 'real-time-split-monitor-reports' / 'Original Text files'
START = 8 * 3600 + 28 * 60
# 黄灯和左转后的全红，考官照配时表另抄的一遍
YELLOW = {87: {2: 3.5}, 88: {1: 3.0, 2: 3.9, 5: 3.0, 6: 3.9}, 89: {2: 3.5, 6: 3.5}, 90: {6: 3.5}}
RED_AFTER_LEFT = 1.0
# 路口：文件里的编号、报告编号、方向 -> （路段，转向 -> 第几段绿灯）
PLACE = {'L1': (1, 87, {'SB': (2, {'T': 2})}),
         'L2': (2, 88, {'NB': (2, {'T': 2, 'L': 5}), 'SB': (3, {'T': 6, 'L': 1})}),
         'L3': (3, 89, {'NB': (3, {'T': 6, 'L': 6}), 'SB': (4, {'T': 2, 'L': 2})}),
         'L4': (4, 90, {'NB': (4, {'T': 6, 'L': 6})})}


def read_cars():
    use = {'Vehicle_ID': 'i4', 'Frame_ID': 'i4', 'Global_Time': 'i8', 'v_Vel': 'f4', 'Int_ID': 'i1', 'Section_ID': 'i1',
           'Direction': 'i1', 'Movement': 'i1'}
    d = pd.read_csv(RAW / 'NGSIM__Lankershim_Vehicle_Trajectories.csv', usecols=list(use), dtype=use)
    half = d.Global_Time - 100 * d.Frame_ID
    d['car'] = (half != half.min()).astype('i4') * 100000 + d.Vehicle_ID
    d['t'] = (d.Global_Time - 1118935680000) / 1000
    d = d.sort_values(['car', 't'], ignore_index=True)
    out = defaultdict(list)
    for car, g in d.groupby('car', sort=False):
        t, v, place, sec, way, turn = (g[k].values for k in ('t', 'v_Vel', 'Int_ID', 'Section_ID', 'Direction', 'Movement'))
        for j, (iid, _, ways) in PLACE.items():
            enter = np.flatnonzero((place == iid) & (np.r_[0, place[:-1]] == 0))
            for w, (s, _) in ways.items():
                q = np.flatnonzero((sec == s) & (way == {'NB': 2, 'SB': 4}[w]))
                if len(q) and len(enter) and t[q[0]] <= t[enter[0]] <= t[q[-1]] + 10:
                    slow = q[v[q] < 5]
                    out[j, w].append((int(car), t[enter[0]], {1: 'T', 2: 'L', 3: 'R'}.get(turn[enter[0]]), t[slow[0]] if len(slow) else None))
    return out


def read_report(node):
    out = []
    for line in open(REPORT / f'RSM{node:03d}-061605.txt', errors='replace'):
        p = line.split()
        if len(p) >= 12 and p[0].count(':') == 2 and p[0][0].isdigit():
            h, m, s = map(int, p[0].split(':'))
            t = h * 3600 + m * 60 + s - START
            if -500 < t < 2400:
                out.append((t, [int(x) for x in p[-8:]]))
    return out


def lights(report, node, phase, shift):
    out = []
    for t, g in report:
        end = t + shift
        if node == 88 and phase in (1, 5):              # 左转绿灯排在后一段直行绿灯前面
            end -= g[phase] + YELLOW[node][phase] + RED_AFTER_LEFT
        if g[phase - 1] > 0:
            out.append((end - g[phase - 1], end, end + YELLOW[node][phase]))
    return sorted(out)


def share_red(t, lamp):
    g, r = np.array([x[0] for x in lamp]), np.array([x[2] for x in lamp])
    k = np.searchsorted(g, t, side='right') - 1
    return ~((k >= 0) & (t <= r[np.clip(k, 0, None)] + 2))


def main():
    cars, out, shifts = read_cars(), {}, {}
    for j, (_, node, ways) in PLACE.items():
        rep, tries = read_report(node), []
        for shift in np.arange(-50, 50.5, 0.5):
            red = [share_red(np.array([c[1] for c in cars[j, w] if c[2] == m]), lights(rep, node, ph, shift))
                   for w, (_, turns) in ways.items() for m, ph in turns.items()]
            tries.append((np.concatenate(red).mean(), shift))
        low = min(tries)[0]
        shifts[j] = float(np.median([s for b, s in tries if b <= low + 1e-9]))
        for w, (_, turns) in ways.items():
            for m, ph in turns.items():
                lamp = []
                for g, e, r in lights(rep, node, ph, shifts[j]):
                    if lamp and g - lamp[-1][2] <= 1:      # 中间没有红灯，接成一段
                        lamp[-1] = (lamp[-1][0], e, r)
                    else:
                        lamp.append((g, e, r))
                for pid, a, b in (('L-0828', 0, 1020), ('L-0845', 1020, 1920)):
                    kinds = []
                    for before, (g, e, r) in zip(lamp, lamp[1:]):
                        if before[2] < 0 or not a <= e < b:
                            continue
                        mine = [c for c in cars[j, w] if c[2] == m]
                        left = any(c[3] is not None and c[3] < e - 10 and c[1] > r + 2 for c in mine)
                        queue = [e - c[1] for c in mine if before[2] + 2 < c[1] <= r + 2 and c[3] is not None]
                        kinds.append('fail' if left else 'slack' if (min(queue) if queue else e - g) >= 15 else 'tight')
                    k, f, s = len(kinds), kinds.count('fail'), kinds.count('slack')
                    out[f'{pid}|{j}|{w}|{m}'] = [k, f, s, 'short' if f >= math.ceil(k / 3 - 1e-9) else
                                                'spare' if s >= math.ceil(2 * k / 3 - 1e-9) and f <= 1 else 'unsure']
    old = {u['id']: u for u in json.loads((ROOT / 'results' / 'lankershim_units.json').read_text(encoding='utf-8')) if u['status'] == 'ok'}
    r = {'directions': len(old), 'same_truth': sum(out[k][3] == u['truth'] for k, u in old.items()),
         'same_counts_too': sum(out[k] == [u['K'], u['F'], u['S'], u['truth']] for k, u in old.items()), 'shift_s': shifts,
         'mine': {k: out[k] for k in old}}
    (ROOT / 'results' / 'independent_check_la.json').write_text(json.dumps(r, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    sys.stdout.reconfigure(encoding='utf-8')
    print({k: v for k, v in r.items() if k != 'mine'})
    for k, u in old.items():
        if out[k] != [u['K'], u['F'], u['S'], u['truth']]:
            print(k, '原来', [u['K'], u['F'], u['S'], u['truth']], '重算', out[k])


if __name__ == '__main__':
    main()
