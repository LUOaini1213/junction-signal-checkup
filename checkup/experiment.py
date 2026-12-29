"""抽样试验：同一批抽样上比较四种办法。洛杉矶和考试用同一段代码。"""
import numpy as np
import pandas as pd

from . import config as C
from . import decide, sample

RULES = ('按周期算', '满 N 辆才说', '不管车多少都给建议', '谁停得最久就给谁')


def say_all(draws):
    """给每一行抽样结果加上前三种办法各说了什么。"""
    d = draws.copy()
    z = list(zip(d.K, d.n, d.m_fail, d.m_slack, d.n_cars))
    d[RULES[0]] = [decide.decide(k, n, f, s)['verdict'] for k, n, f, s, c in z]
    d[RULES[1]] = [decide.by_count(k, n, f, s, c, C.LEAST_CARS) for k, n, f, s, c in z]
    d[RULES[2]] = [decide.always(n, f, s) for k, n, f, s, c in z]
    return d


def tally(d, rule):
    """说对、说错、没给建议。每个方向每次抽样算一次。"""
    said, truth = d[rule], d.truth
    spoke = said.isin(['short', 'spare'])
    right, wrong = spoke & (said == truth), spoke & (said != truth)
    n = len(d)
    return {'n': n, 'right': int(right.sum()), 'wrong': int(wrong.sum()), 'silent': int(n - spoke.sum()),
            'said_short': int((said == 'short').sum()), 'wrong_short': int((wrong & (said == 'short')).sum()),
            'said_spare': int((said == 'spare').sum()), 'wrong_spare': int((wrong & (said == 'spare')).sum()),
            'few': int((said == 'few').sum()), 'spoke_share': round(float(spoke.mean()), 4) if n else 0.0,
            'wrong_share': round(float(wrong.sum() / spoke.sum()), 4) if spoke.any() else None}


def tally_longest(d):
    """谁停得最久就给谁：每个路口每个时段每次抽样只说一句。"""
    rows = []
    d = d.assign(place=d.unit.str.rsplit('|', n=2).str[0])
    for (rate, draw, place), g in d.groupby(['rate', 'draw', 'place']):
        w = decide.longest_wait(dict(zip(g.unit, g.mean_wait)))
        t = dict(zip(g.unit, g.truth)).get(w)
        rows.append((rate, w, t))
    r = pd.DataFrame(rows, columns=['rate', 'unit', 'truth'])

    def one(x):
        spoke = x.unit.notna()
        wrong = spoke & (x.truth != 'short')
        return {'n': len(x), 'right': int((spoke & ~wrong).sum()), 'wrong': int(wrong.sum()),
                'silent': int((~spoke).sum()), 'spoke_share': round(float(spoke.mean()), 4),
                'wrong_share': round(float(wrong.sum() / spoke.sum()), 4) if spoke.any() else None}
    return {'all': one(r), 'by_rate': {str(k): one(g) for k, g in r.groupby('rate')}}


def spread(d, rule, times=2000, seed=C.SEED):
    """说错比例的 95% 范围。按方向整组重抽：200 次抽样来自同一批车，不能当 200 份独立证据。"""
    spoke = d[rule].isin(['short', 'spare'])
    g = pd.DataFrame({'unit': d.unit, 's': spoke, 'w': spoke & (d[rule] != d.truth)}).groupby('unit').sum()
    s, w = g.s.values, g.w.values
    if s.sum() == 0:
        return None
    rng = np.random.default_rng(seed)
    i = rng.integers(0, len(s), (times, len(s)))
    top, bot = w[i].sum(1), s[i].sum(1)
    x = top[bot > 0] / bot[bot > 0]
    return [round(float(v), 4) for v in np.quantile(x, [0.025, 0.975])]


def summarise(draws):
    d = say_all(draws)
    out = {}
    for rule in RULES[:3]:
        out[rule] = {'all': tally(d, rule), 'range95': spread(d, rule),
                     'by_rate': {str(r): tally(g, rule) for r, g in d.groupby('rate')},
                     'by_truth': {t: tally(g, rule) for t, g in d.groupby('truth')},
                     'by_unit': {u: {str(r): tally(x, rule) for r, x in g.groupby('rate')}
                                 for u, g in d.groupby('unit')}}
    out[RULES[3]] = tally_longest(d)
    return out


def cars_needed(unit, counts=(3, 5, 8, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120, 150), draws=400, seed=C.SEED):
    """正好看到 c 辆车时，工具说对、说错、没给建议各占多少。"""
    everyone = unit['cars'].car.values
    car, cyc, kind = unit['ev'].car.values, unit['ev'].cycle.values, unit['ev'].kind.values
    out = []
    for c in counts:
        if c > len(everyone):
            break
        rng = np.random.default_rng([seed, c])
        said = []
        for _ in range(draws):
            n, f, s = sample.count(car, cyc, kind, rng.choice(everyone, c, replace=False))
            said.append(decide.decide(unit['K'], n, f, s)['verdict'])
        said = np.array(said)
        out.append({'cars': c, 'short': round(float((said == 'short').mean()), 4),
                    'spare': round(float((said == 'spare').mean()), 4),
                    'few': round(float((said == 'few').mean()), 4)})
    return out


def green_starts(units):
    """只用轨迹推算绿灯开始，和变灯记录比。只比直行方向，左转车少的时候推不出来。"""
    from .greenstart import compare
    diffs, missed, rows = [], 0, {}
    for u in units:
        if u['status'] != 'ok' or u['move'] != 'T':
            continue
        d, m = compare(u['cars'], u['cyc'])
        diffs += d
        missed += m
        rows[u['id']] = {'found': len(d), 'missed': m,
                         'mean_abs_s': round(float(np.mean(np.abs(d))), 2) if d else None}
    a = np.array(diffs)
    return {'found': len(a), 'missed': missed, 'mean_abs_s': round(float(np.abs(a).mean()), 2),
            'median_s': round(float(np.median(a)), 2), 'within_2s': round(float((np.abs(a) <= 2).mean()), 4),
            'worst_s': round(float(np.abs(a).max()), 1), 'by_unit': rows}


def describe(units):
    """每个方向一行，给网页和说明用。不含单辆车的位置。"""
    out = []
    for u in units:
        r = {k: u[k] for k in ('id', 'period', 'junction', 'direction', 'move', 'status')}
        if u['status'] == 'ok':
            c = u['cars']
            r.update(n_cars=u['n_cars'], K=u['K'], F=u['F'], S=u['S'], truth=u['truth'],
                     mean_wait=round(float(c.stopped.mean()), 1), cycles=u['cycles'].round(1).to_dict('records'))
        elif 'n_cars' in u:
            r['n_cars'] = u['n_cars']
        out.append(r)
    return out
