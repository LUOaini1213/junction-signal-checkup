"""用假数据走一遍考试的路，保证另一个人真跑的时候不会半路出错。"""
import pytest

import exam
from checkup import cycles, load, signals
from make_fixture import make


@pytest.fixture(scope='module')
def units(tmp_path_factory):
    csv, sig = make(tmp_path_factory.mktemp('fake'))
    d = load.read_tracks(csv, 'peachtree')
    vis = load.visible_length(d, 'peachtree')
    p = load.passes(d, 'peachtree')
    s, _ = signals.peachtree(sig, p)
    return {u['id']: u for u in cycles.build_units(p, s, 'peachtree', vis)}


def test_known_answers(units):
    for t in ('P-1245', 'P-1600'):
        assert units[f'{t}|P11|SB|T']['truth'] == 'short' and units[f'{t}|P11|SB|T']['F'] == 8  # 最后一轮剩下的车没有写进假数据
        assert units[f'{t}|P12|NB|T']['truth'] == 'spare'
        assert units[f'{t}|P10|NB|T']['status'] == 'blind' and units[f'{t}|P14|EB|T']['status'] == 'blind'


def test_first_partial_green_still_opens_a_cycle(units):
    c = units['P-1245|P11|NB|T']['cyc']
    assert abs(c.red[0] - 8.6) < 0.01 and abs(c.green[0] - 58.6) < 0.01


def test_traffic_exam_runs_only_once(tmp_path):
    (tmp_path / 'x_report.json').write_text('{}', encoding='utf-8')
    with pytest.raises(SystemExit, match='已经考过了'):
        exam.traffic(None, None, tmp_path, 'x_')


def test_exam_refuses_changed_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(exam, 'frozen_state', lambda: {'changed_since_frozen': ['checkup/config.py']})
    with pytest.raises(SystemExit, match='规则被改过'):
        exam.traffic(None, None, tmp_path, 'x_')


def tally(spoke, wrong, short=0, wrong_short=0, n=1000):
    return {'all': {'spoke_share': spoke / n, 'wrong_share': wrong / spoke if spoke else None, 'said_short': short,
                    'wrong_short': wrong_short}, 'by_rate': {'0.1': {'wrong_share': wrong / spoke if spoke else None}}}


def test_verdict_follows_the_written_line():
    a, b = exam.experiment.RULES[:2]
    assert exam.judge_result({a: tally(200, 10), b: tally(100, 0)})['recommend'] == '按周期算'
    assert not exam.judge_result({a: tally(200, 11), b: tally(100, 0)})['cycle_rule_passes']
    assert '辆才说' in exam.judge_result({a: tally(200, 0), b: tally(300, 3)})['recommend']
    assert exam.judge_result({a: tally(200, 0), b: tally(300, 30)})['recommend'] == '按周期算'
    # 合起来没超线，但「绿灯不够」这一句错得多，也不算过
    assert not exam.judge_result({a: tally(200, 4, 20, 4), b: tally(1, 1)})['cycle_rule_passes']
