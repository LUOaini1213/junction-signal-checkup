"""抽车：假装只有一部分车开着导航，看判断会不会变。"""
import numpy as np
import pandas as pd

from . import config as C
from .decide import cycle_table


def _compact(unit):
    """把一个单元的证据压成数组，抽样时不用反复查表。"""
    ev = unit['ev']
    wait = unit['cars'].set_index('car').stopped
    return ev.car.values, ev.cycle.values, ev.kind.values, wait


def count(ev_car, ev_cycle, ev_kind, picked):
    keep = np.isin(ev_car, picked)
    t = cycle_table(pd.DataFrame({'car': ev_car[keep], 'cycle': ev_cycle[keep], 'kind': ev_kind[keep]}))
    kinds = list(t.values())
    return len(t), kinds.count('fail'), kinds.count('slack')


def draw_table(units, rates=C.RATES, draws=C.DRAWS, seed=C.SEED):
    """每个比例抽 draws 次。抽的是整条路上的车：同一辆车在每个路口要么都看得到，要么都看不到。"""
    ok = [u for u in units if u['status'] == 'ok']
    comp = {u['id']: _compact(u) for u in ok}
    everyone = np.unique(np.concatenate([u['cars'].car.values for u in ok]))
    rows = []
    for i, rate in enumerate(rates):
        rng = np.random.default_rng([seed, i])
        for d in range(draws):
            picked = everyone[rng.random(len(everyone)) < rate]
            for u in ok:
                car, cyc, kind, wait = comp[u['id']]
                n, mf, ms = count(car, cyc, kind, picked)
                w = wait[wait.index.isin(picked)]
                rows.append((rate, d, u['id'], u['truth'], u['K'], len(w), n, mf, ms,
                             float(w.mean()) if len(w) else np.nan))
    return pd.DataFrame(rows, columns=['rate', 'draw', 'unit', 'truth', 'K', 'n_cars', 'n', 'm_fail', 'm_slack',
                                       'mean_wait'])


def cycle_pool(units, move='T'):
    """真实周期的池子，给「重新拼的时段」用。每个周期带着自己那几辆车的证据。"""
    pool = {'fail': [], 'slack': [], 'tight': []}
    for u in units:
        if u['status'] != 'ok' or (move and u['move'] != move and u['truth'] == 'spare'):
            continue
        for c in u['cycles'].itertuples():
            e = u['ev'][u['ev'].cycle == c.cycle]
            if len(e):
                pool[c.kind].append(list(e.kind))
    return pool


def redeal(pool, plan, rate, draws, rng):
    """按 plan（例如 {'slack':5,'tight':4}）从池子里有放回地抽真实周期拼成一个时段，再抽车。合成。

    返回每次的（覆盖几个周期，几个没放完，几个有富余，抽到几辆车）。
    """
    rows = []
    for _ in range(draws):
        n = mf = ms = cars = 0
        for kind, m in plan.items():
            for i in rng.integers(0, len(pool[kind]), m):
                all_kinds = np.array(pool[kind][i])
                seen = all_kinds[rng.random(len(all_kinds)) < rate]
                if len(seen) == 0:
                    continue
                n += 1
                cars += len(seen)
                if (seen == 'fail').any():
                    mf += 1
                elif (seen == 'free').any() and not (seen == 'late').any():
                    ms += 1
        rows.append((n, mf, ms, cars))
    return np.array(rows)


def one_short(k):
    """差一个周期就够得上结论的拼法。工具在这些时段里开口就是说错。"""
    from .cycles import need
    nf, ns = need(k)
    return {
        '有富余的少一个，其余刚好': ('spare', {'slack': ns - 1, 'tight': k - ns + 1}),
        '有富余的少一个，另有一个没放完': ('spare', {'slack': ns - 1, 'tight': k - ns, 'fail': 1}),
        '其余全有富余，两个没放完': ('spare', {'slack': k - 2, 'fail': 2}),
        '没放完的少一个，其余刚好': ('short', {'fail': nf - 1, 'tight': k - nf + 1}),
        '没放完的少一个，其余有富余': ('short', {'fail': nf - 1, 'slack': k - nf + 1}),
    }
