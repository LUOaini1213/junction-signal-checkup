"""读原始文件这一段：方向、转向、路口、时段、变灯记录有没有对错号。考官故意改坏代码时有 10 处没被发现，补了这些。"""
import csv
import inspect
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

import build_page
from checkup import config as C
from checkup import greenstart, load, signals, tools

HEAD = ['Vehicle_ID', 'Frame_ID', 'Global_Time', 'Local_Y', 'v_Vel', 'Lane_ID', 'Int_ID', 'Section_ID', 'Direction', 'Movement']
NOON, FOUR = 1163018600, 1163030300


def drive(vid, base, start, section, junction, direction, movement, wait=0):
    """一辆车：在 section 里开 30 帧，等 wait 帧（不在任何路段里），再进路口 5 帧。"""
    rows = [(vid, f, base + 100 * f, 1000 + f, 30.0, 1, 0, section, direction, 0) for f in range(start, start + 30)]
    a = start + 30 + wait
    rows += [(vid, f, base + 100 * f, 1000 + f, 30.0, 0, 0, 0, direction, 0) for f in range(start + 30, a)]
    return rows + [(vid, f, base + 100 * f, 1000 + f, 30.0, 0, junction, 0, direction, movement) for f in range(a, a + 5)]


@pytest.fixture
def passed(tmp_path):
    rows = (drive(1, NOON, 100, 5, 5, 2, 1) + drive(2, NOON, 200, 5, 5, 2, 2) + drive(3, NOON, 300, 5, 5, 2, 3)     # 第 14 街往北：直行、左转、右转
            + drive(1, FOUR, 400, 4, 3, 4, 1)                                                                      # 下午另一辆 1 号车，第 12 街往南
            + drive(4, NOON, 500, 4, 4, 2, 1)                                                                      # 往北过第 13 街，没有灯
            + drive(5, NOON, 600, 2, 2, 2, 1, wait=1500))                                                          # 离开路段两分半钟后才进路口
    f = tmp_path / 't.csv'
    with f.open('w', newline='', encoding='ascii') as h:
        w = csv.writer(h)
        w.writerow(HEAD)
        w.writerows(rows)
    p = load.passes(load.read_tracks(f, 'peachtree'), 'peachtree')
    return {(r.period, r.car % 100000): r for r in p.itertuples()}


def test_street_direction_and_turn(passed):
    for car, move in ((1, 'T'), (2, 'L'), (3, 'R')):
        r = passed['P-1245', car]
        assert (r.junction, r.direction, r.move) == ('P14', 'NB', move)
    assert passed['P-1245', 1].cross == 13.0                                # 第 130 帧是第 13 秒


def test_same_number_in_two_periods_is_two_cars(passed):
    r = passed['P-1600', 1]
    assert (r.junction, r.direction, r.move) == ('P12', 'SB', 'T') and r.car != passed['P-1245', 1].car


def test_street_without_a_signal_is_left_out(passed):
    assert ('P-1245', 4) not in passed


def test_car_that_comes_back_later_did_not_cross_then(passed):
    assert np.isnan(passed['P-1245', 5].cross)


def test_every_log_goes_to_its_own_junction_direction_and_period(tmp_path):
    """每个文件的绿灯开始都写一个不同的数，读出来必须各归各位。"""
    want, n = {}, 0
    for j, name in (('P10', '10th'), ('P11', '11th'), ('P12', '12th'), ('P14', '14th')):
        for d in ('NB', 'SB', 'EB', 'WB'):
            for part, tag in ((0, '1245-0100'), (1, '0400-0415')):
                n += 1
                (tmp_path / f'Peachtree_{name}_{d}_{tag}.txt').write_text(
                    f'BG_Thru\tBY_Thru\tBR_Thru\n{1000 + n}\t{1300 + n}\t{1336 + n}\n', encoding='ascii')
                want[j, d, part] = round((1000 + n) / 10, 1)
    p = pd.DataFrame({'junction': [], 'direction': [], 'move': [], 'period': [], 'cross': []})
    s, _ = signals.peachtree(tmp_path, p)
    s = s[s.move == 'T']
    assert {(r.junction, r.direction, r.part): r.green for r in s.itertuples()} == want


def test_periods_are_the_right_hours():
    """文件里的钟按太平洋时间算才是 12:45 和 16:00（路在亚特兰大，差三小时），第 1 帧正好是整点。"""
    west = timezone(timedelta(hours=-8))
    per = C.CITIES['peachtree']['periods']
    for pid, clock, tag in (('P-1245', (12, 45), '1245-0100'), ('P-1600', (16, 0), '0400-0415')):
        assert datetime.fromtimestamp(per[pid]['base'] + 100, west) == datetime(2006, 11, 8, *clock, tzinfo=west)
        assert per[pid]['file'] == tag and per[pid]['name'].startswith('%02d:%02d' % clock)
    summer = timezone(timedelta(hours=-7))
    assert load.LANK_T0 / 1000 == datetime(2005, 6, 16, 8, 28, tzinfo=summer).timestamp()


def test_yellow_and_all_red_match_the_timing_sheets():
    """考官照着四张配时表第 2 页另抄了一遍。"""
    yellow = {87: {2: 3.5, 4: 3.5, 6: 3.5}, 88: {1: 3.0, 2: 3.9, 3: 3.5, 4: 3.5, 5: 3.0, 6: 3.9},
              89: {2: 3.5, 5: 3.0, 6: 3.5}, 90: {2: 3.5, 5: 3.0, 6: 3.5}}
    red = {87: {2: 0.5, 4: 0.5, 6: 0.5}, 88: {1: 1.0, 2: 1.5, 3: 2.4, 4: 2.4, 5: 1.0, 6: 1.5},
           89: {2: 1.0, 5: 0.5, 6: 1.0}, 90: {2: 1.0, 5: 0.5, 6: 1.0}}
    assert signals.YELLOW == yellow and signals.ALLRED == red


def test_tools_assume_a_fifth_of_cars_unless_told():
    for f in tools.TOOLS.values():
        assert inspect.signature(f).parameters['share'].default == 0.2 and f('L2', 'L-0845')['share'] == 0.2
    assert '假设 20% 的车' in tools.write_checkup('L2', 'L-0845')['text']


def test_page_clock():
    assert build_page.clock('P-1600', 'peachtree', 75) == '16:01'
    assert build_page.clock('L-0845', 'lankershim', 1020 + 61) == '08:46'


def test_two_lone_cars_do_not_make_a_green():
    row = {'stop1': 10.0, 'y_out': 0.0, 'y_stop': -10.0}
    q = pd.DataFrame([{**row, 'moved': 30.0, 'cross': 34.0}, {**row, 'moved': 90.0, 'cross': 94.0}])
    assert len(greenstart.estimate(q)) == 0
