"""把一个方向的证据整理成一张卡片。网页、工具、说明文字都只读卡片里的数。"""
import numpy as np

from . import config as C
from . import decide

SHARES = (0.02, 0.05, 0.10, 0.20, 0.30, 1.0)
ORDER = {'short': 0, 'unsure': 2, 'few': 3, 'spare': 4, 'blind': 5, 'too_quiet': 5, 'no_signal': 5}


def pick(units, share, seed=C.SEED):
    """一次固定的抽车（和抽样试验的第一次相同），让每次打开看到的都一样。"""
    everyone = np.unique(np.concatenate([u['cars'].car.values for u in units if u['status'] == 'ok']))
    if share >= 1:
        return everyone
    rng = np.random.default_rng([seed, C.RATES.index(share)])
    return everyone[rng.random(len(everyone)) < share]


def card(unit, picked, share):
    base = {k: unit[k] for k in ('id', 'period', 'junction', 'direction', 'move')}
    base['share'] = share
    if unit['status'] != 'ok':
        return {**base, 'verdict': unit['status']}
    r = decide.judge(unit, set(picked))
    seen = unit['cars'][unit['cars'].car.isin(picked)]
    cyc = [{'cycle': int(c.cycle), 'end': round(float(c.end), 1), 'green_s': round(float(c.green_s), 1),
            'sign': r['cycles'].get(int(c.cycle), 'none')} for c in unit['cycles'].itertuples()]
    return {**base, 'verdict': r['verdict'], 'K': r['K'], 'n': r['n'], 'm_fail': r['m_fail'],
            'm_slack': r['m_slack'], 'n_cars': r['n_cars'],
            'wait': int(round(float(seen.stopped.mean()))) if len(seen) else None, 'cycles': cyc}


def rank_key(c):
    """排序：先是绿灯不够；再是已经看到没放完、但还不够开口的；最后是有空和不能判断的。"""
    v = c['verdict']
    first = 1 if v in ('few', 'unsure') and c.get('m_fail', 0) > 0 else ORDER[v]
    return (first, -c.get('m_fail', 0), -(c.get('wait') or 0), c['id'])


def build(units):
    out = []
    for share in SHARES:
        picked = pick(units, share)
        out += [card(u, picked, share) for u in units]
    return out
