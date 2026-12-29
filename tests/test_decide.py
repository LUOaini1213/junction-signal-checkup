from math import isclose

import numpy as np
import pandas as pd

from checkup import config as C
from checkup import decide, sample


def test_lucky_by_hand():
    # 9 个周期里 2 个没放完，随手摸 2 个全是它们：1 / C(9,2) = 1/36
    assert isclose(decide.lucky(9, 2, 2, 2), 1 / 36)
    assert isclose(decide.lucky(9, 2, 3, 2), 7 / 84)
    assert decide.lucky(9, 2, 5, 3) == 0          # 只有 2 个，不可能摸到 3 个
    assert decide.lucky(9, 2, 4, 0) == 1.0


def test_lucky_miss_by_hand():
    # 9 个里有 2 个没放完，看到 7 个有富余的恰好全避开：1/36
    assert isclose(decide.lucky_miss(9, 7), 1 / 36)
    assert decide.lucky_miss(9, 8) == 0


def test_short_needs_three_different_cycles():
    assert decide.decide(9, 9, 3, 0)['verdict'] == 'short'
    assert decide.decide(9, 3, 3, 0)['verdict'] == 'short'
    assert decide.decide(9, 9, 2, 0)['verdict'] == 'unsure'
    assert decide.decide(9, 2, 2, 0)['verdict'] == 'few'


def test_spare_needs_eight_of_nine():
    assert decide.decide(9, 9, 0, 8)['verdict'] == 'spare'
    assert decide.decide(9, 9, 0, 7)['verdict'] == 'unsure'
    assert decide.decide(9, 9, 1, 8)['verdict'] != 'spare'      # 亲眼看到一轮没放完，就不说有空


def test_too_few_cars():
    assert decide.decide(9, 0, 0, 0)['verdict'] == 'few'
    assert decide.decide(9, 7, 0, 7)['verdict'] == 'few'
    assert decide.decide(9, 8, 0, 0)['verdict'] == 'unsure'


def test_looser_line_speaks_more():
    assert decide.decide(9, 9, 0, 7, alpha=0.05)['verdict'] == 'spare'
    assert C.ALPHA == 0.02


def test_fewest_cycles():
    assert decide.fewest_cycles(9) == (3, 8)
    assert decide.fewest_cycles(10) == (3, 9)


def test_five_cars_in_one_queue_are_one_piece_of_evidence():
    ev = pd.DataFrame({'car': range(5), 'cycle': [0] * 5, 'kind': ['fail'] * 5})
    t = decide.cycle_table(ev)
    assert t == {0: 'fail'}
    assert decide.decide(9, len(t), 1, 0)['verdict'] == 'few'


def test_cycle_table_priority():
    ev = pd.DataFrame({'car': [1, 2, 3, 4, 5, 6], 'cycle': [0, 0, 1, 1, 2, 3],
                       'kind': ['free', 'fail', 'free', 'late', 'free', 'pass']})
    assert decide.cycle_table(ev) == {0: 'fail', 1: 'seen', 2: 'slack', 3: 'seen'}
    assert decide.cycle_table(ev, cars=[1, 3]) == {0: 'slack', 1: 'slack'}


def test_baselines():
    assert decide.always(1, 1, 0) == 'short' and decide.always(3, 0, 0) == 'spare' and decide.always(0, 0, 0) == 'few'
    assert decide.always(4, 1, 2) == 'spare' and decide.always(4, 2, 2) == 'short'
    assert decide.by_count(9, 3, 1, 0, 14, 15) == 'few'
    assert decide.by_count(9, 3, 1, 0, 15, 15) == 'short'
    assert decide.by_count(9, 9, 2, 7, 60, 15) == 'unsure'
    assert decide.by_count(9, 9, 1, 8, 60, 15) == 'spare'
    assert decide.longest_wait({'a': 3.0, 'b': 9.0, 'c': None, 'd': float('nan')}) == 'b'
    assert decide.longest_wait({'a': 0.0, 'b': None}) is None


def test_redealt_periods_are_one_cycle_short():
    from checkup.cycles import verdict
    for k in (7, 9, 10):
        for name, (claim, plan) in sample.one_short(k).items():
            kinds = [x for x, m in plan.items() for _ in range(m)]
            assert len(kinds) == k and verdict(kinds) != claim, name


def test_redeal_counts():
    pool = {'fail': [['fail', 'late']], 'slack': [['free']], 'tight': [['late']]}
    a = sample.redeal(pool, {'fail': 2, 'slack': 6, 'tight': 1}, 1.0, 3, np.random.default_rng(0))
    assert (a == [9, 2, 6, 11]).all()
