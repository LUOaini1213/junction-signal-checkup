import numpy as np
import pandas as pd

from checkup import config as C
from checkup import cycles

PER = {'start': 0.0, 'end': 900.0}


def lamp(n=9, green=20.0):
    """每 100 秒一轮，第 50 秒变绿，绿灯 green 秒，黄灯 3 秒。"""
    s = pd.DataFrame({'green': [50.0 + 100 * k for k in range(-1, n)]})
    s['end'], s['yellow_end'] = s.green + green, s.green + green + 3
    return s


def car(i, stop1, cross, vmin=0.0):
    return {'car': i, 'stop1': stop1, 'cross': cross, 'vmin': vmin, 'stopped': 0.0 if np.isnan(stop1) else 10.0}


def kinds(cars, cyc=None):
    ev = cycles.evidence(pd.DataFrame(cars), cycles.cycles_of(lamp(), PER) if cyc is None else cyc)
    return [(int(a), int(b), c) for a, b, c in zip(ev.car, ev.cycle, ev.kind)]


def test_cycle_needs_whole_red_inside_recording():
    c = cycles.cycles_of(lamp(), PER)
    # 第一段绿灯在录像开始之前结束，它后面的红灯不完整，所以从第二段绿灯起算
    assert list(c.green)[:2] == [150.0, 250.0]
    assert (c.red >= 0).all() and (c.end < 900).all()


def test_period_edges_do_not_overlap():
    a = cycles.cycles_of(lamp(20), {'start': 0.0, 'end': 1020.0})
    b = cycles.cycles_of(lamp(20), {'start': 1020.0, 'end': 1920.0})
    assert not set(a.end) & set(b.end) and len(b) == 9


def test_car_left_behind_is_fail_then_counts_again_next_cycle():
    # 第 0 个周期：绿灯 150 到 170。130 秒停下，260 秒才过，等了两个红灯
    assert kinds([car(1, 130.0, 260.0)]) == [(1, 0, 'fail'), (1, 1, 'late')]


def test_stopping_in_last_ten_seconds_is_not_a_failure():
    assert (1, 0, 'fail') in kinds([car(1, 159.9, 260.0)])
    assert (1, 0, 'fail') not in kinds([car(1, 160.1, 260.0)])


def test_two_seconds_of_grace_after_yellow():
    assert kinds([car(1, 130.0, 175.0)]) == [(1, 0, 'late')]
    assert (1, 0, 'fail') in kinds([car(1, 130.0, 175.1)])


def test_free_car_needs_fifteen_seconds_left_and_no_slowing():
    nan = float('nan')
    assert kinds([car(1, nan, 155.0, 30.0)]) == [(1, 0, 'free')]
    assert kinds([car(1, nan, 155.1, 30.0)]) == [(1, 0, 'pass')]
    assert kinds([car(1, nan, 154.0, 9.9)]) == [(1, 0, 'pass')]
    assert kinds([car(1, nan, 149.0, 30.0)]) == [(1, 0, 'pass')]      # 绿灯还没亮就过了，不算


def test_truth_cycle_kinds():
    c = cycles.cycles_of(lamp(), PER)
    nan = float('nan')
    cars = pd.DataFrame([car(1, 130.0, 154.0), car(2, nan, 168.0, 30.0),          # 第 0 轮：停过的车早早放完
                         car(3, 230.0, 262.0),                                     # 第 1 轮：最后才放完
                         car(4, 330.0, 460.0)])                                    # 第 2 轮：没放完
    t = cycles.truth_cycles(cars, c)
    assert list(t.kind[:3]) == ['slack', 'tight', 'fail']
    assert t.left[2] == 1 and t.served[0] == 2


def test_need_and_verdict_edges():
    assert cycles.need(9) == (3, 6) and cycles.need(10) == (4, 7) and cycles.need(7) == (3, 5)
    f, s, t = 'fail', 'slack', 'tight'
    assert cycles.verdict([f] * 3 + [t] * 6) == 'short'
    assert cycles.verdict([f] * 2 + [t] * 7) == 'unsure'
    assert cycles.verdict([s] * 6 + [t] * 3) == 'spare'
    assert cycles.verdict([s] * 5 + [t] * 4) == 'unsure'
    assert cycles.verdict([s] * 8 + [f]) == 'spare'
    assert cycles.verdict([s] * 7 + [f] * 2) == 'unsure'              # 两轮没放完就不能说有空


def test_blind_direction_is_never_judged():
    p = pd.DataFrame([{**car(1, 130.0, 154.0), 'junction': 'L1', 'direction': 'NB', 'move': 'T', 'period': 'L-0828'}])
    s = lamp(20).assign(junction='L1', direction='NB', move='T', part=0)
    u = cycles.build_units(p, s, 'lankershim', {'L1|NB': C.MIN_VISIBLE_FT - 1})
    assert {x['status'] for x in u} == {'blind'}
