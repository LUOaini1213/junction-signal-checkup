"""第 2 步：只用洛杉矶选界线。甲时段上选，乙时段上查，再反过来做一次，取更严的那个。

选的条件（见 docs/design.md）：真实方向里说错不超过开口次数的 5%，单看「绿灯不够」这一句也不超过 5%，
并且在「差一个周期才够得上」的重拼时段里，每一档抽车比例误判都不超过 5%。
"""
import numpy as np
import pandas as pd

from common import DERIVED, RESULTS, read, save
from checkup import config as C
from checkup import cycles, decide, sample

ALPHAS = (0.20, 0.10, 0.05, 0.02)
LEAST = (3, 5, 8, 10, 15, 20, 30, 40)
SIZES = (7, 9, 10)            # 洛杉矶 15 分钟左右真实出现过的周期数
REDEAL = 600


def score(q, said):
    """said：每一行说了什么。返回开口比例和说错比例（合计、每一档）。"""
    q = q.assign(said=said)
    q['spoke'] = q.said.isin(['short', 'spare'])
    q['wrong'] = q.spoke & (q.said != q.truth)
    g = q.groupby('rate').agg(spoke=('spoke', 'sum'), wrong=('wrong', 'sum'), total=('spoke', 'size'))
    return {'spoke_share': round(float(q.spoke.mean()), 4), 'spoke': int(q.spoke.sum()), 'wrong': int(q.wrong.sum()),
            'wrong_share': round(float(q.wrong.sum() / max(1, q.spoke.sum())), 4),
            'said_short': int((q.said == 'short').sum()), 'wrong_short': int((q.wrong & (q.said == 'short')).sum()),
            'by_rate': {str(r): {'spoke_share': round(x.spoke / x.total, 4),
                                 'wrong_share': round(x.wrong / max(1, x.spoke), 4)} for r, x in g.iterrows()}}


def good_on_real(t):
    """真实方向上合不合格：全部的话、单看「绿灯不够」，说错都不超过 5%。"""
    return t['wrong_share'] <= C.PASS_LINE and t['wrong_short'] <= C.PASS_LINE * t['said_short']


def worst_case(pool, say):
    """差一个周期的重拼时段里，每种拼法、每一档比例的误判率。say(k, n, mf, ms, cars) -> 结论。"""
    out = []
    for k in SIZES:
        for i, (name, (claim, plan)) in enumerate(sample.one_short(k).items()):
            for r in C.RATES:
                rng = np.random.default_rng([C.SEED, k, i, int(r * 100)])
                a = sample.redeal(pool, plan, r, REDEAL, rng)
                out.append({'K': k, 'mix': name, 'claim': claim, 'rate': r, 'rows': a})
    def run(fn):
        rows = [{**{x: o[x] for x in ('K', 'mix', 'claim', 'rate')},
                 'wrong': round(float(np.mean([fn(o['K'], *map(int, z)) in ('short', 'spare') for z in o['rows']])), 4)}
                for o in out]
        return rows
    return {name: run(fn) for name, fn in say.items()}


def rules():
    r = {f'a={a}': (lambda k, n, f, s, c, a=a: decide.decide(k, n, f, s, a)['verdict']) for a in ALPHAS}
    r.update({f'N={m}': (lambda k, n, f, s, c, m=m: decide.by_count(k, n, f, s, c, m)) for m in LEAST})
    return r


def main():
    p = pd.read_csv(DERIVED / 'lankershim_passes.csv')
    s = pd.read_csv(DERIVED / 'lankershim_signals.csv')
    meta = read(DERIVED / 'lankershim_meta.json')
    units = cycles.build_units(p, s, 'lankershim', meta['visible_ft'])
    draws = sample.draw_table(units)
    R = rules()
    half = {'甲': 'L-0828', '乙': 'L-0845'}
    table = {}
    for h, pid in half.items():
        q = draws[draws.unit.str.startswith(pid)]
        pool = sample.cycle_pool([u for u in units if u['period'] == pid])
        worst = worst_case(pool, R)
        for name, fn in R.items():
            said = [fn(*x) for x in zip(q.K, q.n, q.m_fail, q.m_slack, q.n_cars)]
            w = max(worst[name], key=lambda x: x['wrong'])
            table[f'{h}|{name}'] = {**score(q, said), 'worst_case': w['wrong'],
                                    'worst_mix': f"{w['K']} 个周期，{w['mix']}，抽 {w['rate']:.0%}"}
    pick = {}
    for h in half:
        good = [a for a in ALPHAS if good_on_real(table[f'{h}|a={a}'])
                and table[f'{h}|a={a}']['worst_case'] <= C.PASS_LINE]
        pick[h] = max(good) if good else None
        good = [m for m in LEAST if good_on_real(table[f'{h}|N={m}'])
                and table[f'{h}|N={m}']['worst_case'] <= C.PASS_LINE]
        pick[h + '_least_both'] = min(good) if good else None
        # 对照办法如果过不了第二条，就只按第一条给它选，免得它一句话都说不了；这样对它更宽松
        good = [m for m in LEAST if good_on_real(table[f'{h}|N={m}'])]
        pick[h + '_least_real_only'] = min(good) if good else None
    final = min(pick['甲'], pick['乙']) if pick['甲'] and pick['乙'] else None
    least = max(pick['甲_least_real_only'], pick['乙_least_real_only'])
    out = {'alphas': ALPHAS, 'least': LEAST, 'pick': pick, 'final_alpha': final, 'final_least': least,
           'config_alpha': C.ALPHA, 'config_least': C.LEAST_CARS, 'table': table}
    save(RESULTS / 'choose_rule.json', out)
    for k, v in table.items():
        print(k, '开口', v['spoke_share'], '说错/开口', v['wrong_share'], '最坏', v['worst_case'], v['worst_mix'])
    print(pick, '最后用 a =', final, ' 满 N 辆 =', least)


if __name__ == '__main__':
    main()
