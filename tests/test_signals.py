import numpy as np
import pandas as pd
import pytest

from checkup import greenstart, signals

REPORT = """ Report Date Generated: 06/17/05
  TIME   TP ST CYC OFS   1   2   3   4   5   6   7   8
00:01:29  9    120  89   0 120   0   0   0 120   0   0
08:28:45  2    100  25  28  30  10  11   0  62   0  27
08:30:25  2    100  25  17  30  22  10   0  51   0  38
08:32:05  2    100  25  24  54   6   0  10  69   0   6
"""


@pytest.fixture
def rep(tmp_path):
    f = tmp_path / 'r.txt'
    f.write_text(REPORT, encoding='ascii')
    return signals.read_split_report(f)


def test_report_rows(rep):
    assert list(rep.stamp) == [45, 145, 245]              # 从 08:28:00 起算的秒数，半夜那行不要
    assert rep.g1[0] == 28 and rep.g2[0] == 30 and rep.g8[2] == 6


def test_left_turn_ends_before_through_starts(rep):
    s = signals.lay_out(rep, 88, 0.0)
    left = s[(s.direction == 'SB') & (s.move == 'L')].iloc[0]
    thru = s[(s.direction == 'NB') & (s.move == 'T')].iloc[0]
    assert thru.end == 45 and thru.green == 15
    assert left.end == 15 - 3.0 - 1.0 and left.end - left.green == 28     # 中间隔着黄灯 3 秒、全红 1 秒


def test_shift_is_recovered(rep):
    s = signals.lay_out(rep, 88, -7.0)
    x = np.concatenate([np.arange(a + 0.2, b, 0.5) for a, b in zip(s.green, s.yellow_end)
                        ])
    p = pd.concat([pd.DataFrame({'direction': d, 'move': m, 'cross': np.concatenate(
        [np.arange(r.green + 0.2, r.yellow_end + 1.8, 0.5) for r in g.itertuples()])})
        for (d, m), g in s.groupby(['direction', 'move'])])
    shift, bad = signals.fit_shift(rep, 88, p)
    assert abs(shift + 7) <= 1 and bad == 0 and len(x)


def test_green_without_red_between_is_one_cycle():
    s = pd.DataFrame({'green': [0.0, 100.0, 200.0], 'end': [100.0, 180.0, 290.0], 'yellow_end': [103.5, 183.5, 293.5]})
    m = signals.merge_green(s)
    assert len(m) == 2 and m.green[0] == 0 and m.end[0] == 180


def test_change_log(tmp_path):
    f = tmp_path / 'a.txt'
    f.write_text('BG_Left\tBY_Left\tBR_Left\tBG_Thru\tBY_Thru\tBR_Thru\n\t\t\t\t167\t204\n723\t821\t857\t723\t1102\t1139\n'
                 '1674\t1674\t1700\t1674\t2069\t2106\n\t\t\t2626\t\t\n', encoding='ascii')
    log = signals.read_change_log(f)
    assert list(log['T'].green) == [-1.0, 72.3, 167.4] and list(log['T'].yellow_end) == [20.4, 113.9, 210.6]
    assert list(log['L'].green) == [72.3]                 # 绿灯 0 秒的那行丢掉
    f.write_text('BG_Thru\tBY_Thru\tBR_Thru\n900\t800\t850\n', encoding='ascii')
    with pytest.raises(ValueError):
        signals.read_change_log(f)


def test_left_borrows_through_green_only_with_evidence():
    assert signals.left_may_use_through([True] * 2 + [False] * 8)
    assert not signals.left_may_use_through([True] + [False] * 9)
    assert not signals.left_may_use_through([])


def test_green_start_from_cars():
    rows = []
    for k in range(4):
        g = 50.0 + 100 * k
        for i in range(4):
            rows.append({'stop1': g - 30 + i, 'moved': g + 2 + 2 * i, 'cross': g + 4 + 2 * i, 'y_out': 0.0, 'y_stop': -20.0 * i})
    cars = pd.DataFrame(rows)
    cyc = pd.DataFrame({'green': [50.0, 150.0, 250.0, 350.0]})
    diff, missed = greenstart.compare(cars, cyc)
    assert missed == 0 and np.allclose(diff, 0)
    lone = pd.DataFrame([{'stop1': 10.0, 'moved': 30.0, 'cross': 34.0, 'y_out': 0.0, 'y_stop': -10.0}])
    assert len(greenstart.estimate(lone)) == 0            # 一辆车自己往前蹭，不当成放行
