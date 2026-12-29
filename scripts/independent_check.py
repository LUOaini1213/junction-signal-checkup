"""另写的一份核对程序：不引用 checkup/ 里的任何代码，从原始文件把主要的数再算一遍，和存下来的结果比。

由负责考试的 AI 助手写，写的人没有参与开发。需要原始数据（python scripts/download.py），约半分钟。
结果存进 results/independent_check.json。

    python scripts/independent_check.py [--redraws 40]
"""
import csv
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW, RES = ROOT / 'data' / 'raw' / 'peachtree', ROOT / 'results'
LOGS = RAW / 'peachtree-street-signal-timing' / 'signal-timing' / 'signal-change' / 'Original Text files'
# Global_Time 减 100 倍 Frame_ID：两个时段各是一个固定的数
PERIOD = {1163018600: ('P-1245', '1245-0100'), 1163030300: ('P-1600', '0400-0415')}
# 路口：文件里的编号、变灯记录的名字、北向进来的路段、南向进来的路段
PLACE = {'P10': (1, '10th', 1, 2), 'P11': (2, '11th', 2, 3), 'P12': (3, '12th', 3, 4), 'P14': (5, '14th', 5, 6)}
CODE = {'NB': 2, 'SB': 4}
RATES = (0.02, 0.05, 0.1, 0.2, 0.3)


def read_tracks():
    tracks = defaultdict(list)
    with open(RAW / 'NGSIM_Peachtree_Vehicle_Trajectories.csv', newline='') as f:
        r = csv.reader(f)
        head = next(r)
        ix = [head.index(k) for k in ('Vehicle_ID', 'Frame_ID', 'Global_Time', 'Local_Y', 'v_Vel', 'Int_ID', 'Section_ID',
                                      'Direction', 'Movement')]
        for row in r:
            v, fr, g, y, vel, i, s, d, m = (row[k] for k in ix)
            fr = int(fr)
            tracks[PERIOD[int(g) - 100 * fr][0], int(v)].append((fr, float(y), float(vel), int(i), int(s), int(d), int(m)))
    for t in tracks.values():
        t.sort()
    return tracks


def read_log(name, direction, tag):
    out = {}
    with open(LOGS / f'Peachtree_{name}_{direction}_{tag}.txt') as f:
        head = [x.strip() for x in f.readline().rstrip('\n').split('\t')]
        rows = [dict(zip(head, (float(x) / 10 if x.strip() else None for x in line.rstrip('\n').split('\t')))) for line in f]
    for move, word in (('T', 'Thru'), ('L', 'Left')):
        if f'BG_{word}' not in head:
            continue
        got = [(r.get(f'BG_{word}'), r.get(f'BY_{word}'), r.get(f'BR_{word}')) for r in rows]
        got = [g for g in got if any(x is not None for x in g)]
        out[move] = []
        for n, (g, y, red) in enumerate(got):
            if g is None and n == 0:
                g = -1.0                        # 录像开始前就已经是绿灯
            if None not in (g, y, red) and y > g:
                out[move].append((g, y, red))
    return out


def in_red(t, log):
    return not any(g <= t <= red + 2 for g, _, red in log)


def join(log, gap):
    out = []
    for g, y, red in sorted(log):
        if out and g - out[-1][2] <= gap:
            out[-1] = (out[-1][0], max(y, out[-1][1]), max(red, out[-1][2]))
        else:
            out.append((g, y, red))
    return out


def passes(tracks):
    out = defaultdict(list)
    for (pid, v), rows in tracks.items():
        for j, (iid, _, nb, sb) in PLACE.items():
            for d, sec in (('NB', nb), ('SB', sb)):
                q = [r for r in rows if r[4] == sec and r[5] == CODE[d]]
                if not q:
                    continue
                first, before = None, 0
                for r in rows:
                    if r[3] == iid and before == 0:
                        first = r
                        break
                    before = r[3]
                if first is None or not q[0][0] <= first[0] <= q[-1][0] + 100:
                    continue
                slow = [r for r in q if r[2] < 5]
                out[pid, j, d].append({'v': v, 'cross': first[0] / 10, 'move': {1: 'T', 2: 'L', 3: 'R'}.get(first[6]),
                                       'stop': slow[0][0] / 10 if slow else None, 'last_stop': slow[-1][0] / 10 if slow else None,
                                       'near': abs(q[-1][1] - slow[-1][1]) <= 45 if slow else False, 'slowest': min(r[2] for r in q)})
    return out


def label(kinds):
    k, f, s = len(kinds), kinds.count('fail'), kinds.count('slack')
    if f >= math.ceil(k / 3 - 1e-9):
        return 'short'
    return 'spare' if s >= math.ceil(2 * k / 3 - 1e-9) and f <= 1 else 'unsure'


def directions(cars, logs):
    out = {}
    for (pid, j, d), all_cars in sorted(cars.items()):
        if (j, d) in (('P10', 'NB'), ('P14', 'SB')):     # 停车线前看不到 200 英尺
            continue
        for move in 'TL':
            log = logs[pid, j, d]
            if move == 'T':
                green = join(log['T'], 1)
            elif 'L' not in log:
                green = join(log['T'], 10)
            else:                                        # 两成以上左转车在直行绿灯里过线，就算直行绿灯时也能左转
                n = both = 0
                for p in ('P-1245', 'P-1600'):
                    for c in cars.get((p, j, d), []):
                        if c['move'] == 'L':
                            n += 1
                            both += in_red(c['cross'], logs[p, j, d]['L']) and not in_red(c['cross'], logs[p, j, d]['T'])
                green = join(log['L'] + (log['T'] if n and both / n >= 0.2 else []), 10)
            cyc = [(a[2], *b) for a, b in zip(green, green[1:]) if a[2] >= 0 and b[1] < 900]
            mine, kinds, ev = [c for c in all_cars if c['move'] == move], [], defaultdict(dict)
            for k, (red0, g, y, red1) in enumerate(cyc):
                left = [c for c in mine if c['stop'] is not None and c['stop'] < y - 10 and c['cross'] > red1 + 2]
                gone = [c for c in mine if red0 + 2 < c['cross'] <= red1 + 2]
                queue = [y - c['cross'] for c in gone if c['stop'] is not None]
                kinds.append('fail' if left else 'slack' if (min(queue) if queue else y - g) >= 15 else 'tight')
                for c in left:
                    ev[c['v']][k] = 'fail'
                for c in gone:
                    m = y - c['cross']
                    ev[c['v']][k] = ('late' if m < 15 and c['stop'] is not None else
                                     'free' if m >= 15 and c['slowest'] >= 10 and c['cross'] >= g else 'pass')
            if len(ev) >= 10:
                out[f'{pid}|{j}|{d}|{move}'] = {'K': len(cyc), 'F': kinds.count('fail'), 'S': kinds.count('slack'),
                                                'truth': label(kinds), 'n_cars': len(ev), 'ev': dict(ev), 'cyc': cyc, 'cars': mine}
    return out


def at_least(k, black, n, m):
    """k 个球里 black 个黑的，摸 n 个，至少 m 个黑的概率。"""
    return 1.0 if m <= 0 else sum(comb(black, x) * comb(k - black, n - x) for x in range(m, min(black, n) + 1)) / comb(k, n)


def by_cycle(k, n, f, s, cars):
    if at_least(k, math.ceil(k / 3 - 1e-9) - 1, n, f) <= 0.02:
        return 'short'
    if f == 0 and max(at_least(k, math.ceil(2 * k / 3 - 1e-9) - 1, n, s), comb(k - 2, s) / comb(k, s)) <= 0.02:
        return 'spare'


def by_15_cars(k, n, f, s, cars):
    if cars < 15 or n == 0:
        return None
    return 'short' if f / n >= 1 / 3 else 'spare' if s / n >= 2 / 3 and f <= 1 else None


def always(k, n, f, s, cars):
    return None if n == 0 else 'short' if f >= s and f > 0 else 'spare'


RULES = {'按周期算': by_cycle, '满 15 辆才说': by_15_cars, '不管车多少都给建议': always}


def redraw(units, seed, draws=200):
    rnd, everyone = random.Random(seed), sorted({(u.split('|')[0], v) for u, x in units.items() for v in x['ev']})
    out = {r: [0, 0, 0] for r in RULES}
    for rate in RATES:
        for _ in range(draws):
            picked = {x for x in everyone if rnd.random() < rate}
            for name, u in units.items():
                seen, cars = defaultdict(set), 0
                for v, e in u['ev'].items():
                    if (name[:6], v) in picked:
                        cars += 1
                        for k, kind in e.items():
                            seen[k].add(kind)
                f = sum('fail' in x for x in seen.values())
                s = sum('free' in x and 'late' not in x and 'fail' not in x for x in seen.values())
                for r, fn in RULES.items():
                    said = fn(u['K'], len(seen), f, s, cars)
                    out[r][2] += 1
                    if said:
                        out[r][0 if said == u['truth'] else 1] += 1
    return {r: {'right': a, 'wrong': b, 'spoke_share': round((a + b) / n, 4), 'wrong_share': round(b / max(1, a + b), 4)}
            for r, (a, b, n) in out.items()}


def green_start(units):
    diff, missed = [], 0
    for name, u in units.items():
        if name[-1] != 'T':
            continue
        go = sorted(c['last_stop'] for c in u['cars'] if c['v'] in u['ev'] and c['stop'] is not None and c['near']
                    and c['cross'] - c['last_stop'] <= 12)
        go = [a for a, b in zip(go, go[1:]) if b - a <= 5]
        est = [x - 2 for i, x in enumerate(go) if i == 0 or x - go[i - 1] > 20]
        for _, g, _, _ in u['cyc']:
            near = [e - g for e in est if abs(e - g) <= 20]
            missed += not near
            diff += [min(near, key=abs)] if near else []
    a = [abs(x) for x in diff]
    return {'found': len(a), 'missed': missed, 'mean_abs_s': round(statistics.mean(a), 2),
            'median_abs_s': round(statistics.median(a), 2), 'within_2s': round(sum(x <= 2 for x in a) / len(a), 4)}


def main(times):
    tracks = read_tracks()
    logs = {(pid, j, d): read_log(name, d, tag) for pid, tag in PERIOD.values() for j, (_, name, _, _) in PLACE.items()
            for d in CODE}
    cars = passes(tracks)
    units = directions(cars, logs)
    old = {u['id']: u for u in json.loads((RES / 'exam_peachtree_units.json').read_text(encoding='utf-8')) if u['status'] == 'ok'}
    keys = ('K', 'F', 'S', 'truth', 'n_cars')
    same = sum(k in units and all(units[k][x] == old[k][x] for x in keys) for k in old)
    tries = [redraw(units, seed) for seed in range(times)]
    again = {}
    for r in RULES:
        w = [t[r]['wrong_share'] for t in tries]
        again[r] = {'mean': round(statistics.mean(w), 4), 'lowest': min(w), 'highest': max(w), 'over_5_percent': sum(x > 0.05 for x in w),
                    'mean_spoke_share': round(statistics.mean(t[r]['spoke_share'] for t in tries), 4)}
    out = {'directions': len(units), 'same_as_exam': same, 'exam_directions': len(old),
           'truth_count': {t: sum(u['truth'] == t for u in units.values()) for t in ('short', 'spare', 'unsure')},
           'green_start': green_start(units), 'redraws': times, 'redraw_wrong_share': again}
    (RES / 'independent_check.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(int(sys.argv[sys.argv.index('--redraws') + 1]) if '--redraws' in sys.argv else 40)
