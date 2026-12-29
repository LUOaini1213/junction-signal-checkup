"""第 3 步：用选好的界线在洛杉矶跑一遍全部结果，存进 results/。只需要 data/derived/。"""
import numpy as np
import pandas as pd

from common import DERIVED, RESULTS, read, save
from checkup import config as C
from checkup import cycles, decide, experiment, sample

p = pd.read_csv(DERIVED / 'lankershim_passes.csv')
s = pd.read_csv(DERIVED / 'lankershim_signals.csv')
meta = read(DERIVED / 'lankershim_meta.json')


def main():
    units = cycles.build_units(p, s, 'lankershim', meta['visible_ft'])
    ok = [u for u in units if u['status'] == 'ok']
    save(RESULTS / 'lankershim_units.json', experiment.describe(units))

    draws = sample.draw_table(units)
    draws.round(2).to_csv(RESULTS / 'lankershim_draws.csv', index=False, lineterminator='\n')
    res = experiment.summarise(draws)
    save(RESULTS / 'lankershim_sampling.json', res)

    save(RESULTS / 'cars_needed.json', {u['id']: {'truth': u['truth'], 'all_cars': u['n_cars'],
                                                  'curve': experiment.cars_needed(u)} for u in ok})
    save(RESULTS / 'green_start.json', experiment.green_starts(units))

    # 标准答案换一种定法，会翻掉几个
    base = {u['id']: u['truth'] for u in ok}
    keep = C.JOIN_BEFORE_END, C.SLACK, C.SHORT_SHARE
    sens = {}
    for name, (j, sl, sh) in {'停下时刻只留 5 秒': (5.0, 15.0, 1 / 3), '停下时刻留 15 秒': (15.0, 15.0, 1 / 3),
                              '富余只要 10 秒': (10.0, 10.0, 1 / 3), '富余要 20 秒': (10.0, 20.0, 1 / 3),
                              '没放完要占一半': (10.0, 15.0, 0.5),
                              '没放完要占一半，停下时刻只留 5 秒': (5.0, 15.0, 0.5)}.items():
        C.JOIN_BEFORE_END, C.SLACK, C.SHORT_SHARE = j, sl, sh
        x = {u['id']: u['truth'] for u in cycles.build_units(p, s, 'lankershim', meta['visible_ft'])
             if u['status'] == 'ok'}
        sens[name] = {k: [base[k], v] for k, v in x.items() if v != base[k]}
    C.JOIN_BEFORE_END, C.SLACK, C.SHORT_SHARE = keep
    save(RESULTS / 'truth_sensitivity.json', {'units': len(base), 'changed': sens})

    # 同一时段多攒几天有没有用：把「环球影城路南向左转」后一段的真实周期重新拼成更长的时段（合成）
    u = next(x for x in ok if x['id'] == 'L-0845|L2|SB|L')
    pool = {k: [list(u['ev'][u['ev'].cycle == c].kind) for c in u['cycles'][u['cycles'].kind == k].cycle]
            for k in ('fail', 'tight')}
    days = {}
    for m in (1, 2, 4, 8):
        k = u['K'] * m
        plan = {'fail': u['F'] * m, 'tight': (u['K'] - u['F']) * m}
        for r in C.RATES:
            rng = np.random.default_rng([C.SEED, m, int(r * 100)])
            a = sample.redeal(pool, plan, r, 400, rng)
            v = [decide.decide(k, *map(int, x[:3]))['verdict'] for x in a]
            days.setdefault(str(m), {})[str(r)] = round(float(np.mean([z == 'short' for z in v])), 4)
    save(RESULTS / 'more_days.json', {'unit': u['id'], 'share_said_short': days})

    save(RESULTS / 'needed_cycles.json', {str(k): decide.fewest_cycles(k) for k in range(5, 13)})
    for r in experiment.RULES:
        print(r, res[r]['all'], res[r].get('range95'))
        print('   ', {k: (v['spoke_share'], v['wrong_share']) for k, v in res[r]['by_rate'].items()})
    print({k: v for k, v in res['按周期算']['by_unit']['L-0845|L2|SB|L'].items()})


if __name__ == '__main__':
    main()
