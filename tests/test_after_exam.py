"""考试成绩能不能从仓库里的东西重算出来；封存题的打分对不对；考后补的听问题规则。"""
import json

import pandas as pd
import pytest

import after_exam
import score_sealed
from checkup import cards, experiment, route, sample
from checkup import config as C
from common import RESULTS, read


@pytest.fixture(scope='module')
def units():
    return after_exam.peachtree_units()


def test_exam_labels_and_cards_are_reproduced(units):
    assert json.loads(json.dumps(experiment.describe(units))) == read(RESULTS / 'exam_peachtree_units.json')
    assert json.loads(json.dumps(cards.build(units))) == read(RESULTS / 'cards_peachtree.json')


def test_exam_draws_are_reproduced(units):
    a = sample.draw_table(units, draws=3)
    b = pd.read_csv(RESULTS / 'exam_peachtree_draws.csv')
    b = b[b.draw < 3].reset_index(drop=True)
    cols = ['rate', 'draw', 'unit', 'truth', 'K', 'n_cars', 'n', 'm_fail', 'm_slack']
    pd.testing.assert_frame_equal(a[cols].reset_index(drop=True), b[cols], check_dtype=False)


def test_report_matches_draws():
    d = experiment.say_all(pd.read_csv(RESULTS / 'exam_peachtree_draws.csv'))
    r = read(RESULTS / 'exam_peachtree_report.json')
    assert r['changed_since_frozen'] == [] and r['head'] == r['frozen_commit']
    for k in experiment.RULES[:3]:
        assert experiment.tally(d, k) == r['methods'][k]
    assert experiment.tally_longest(d)['all'] == r['methods'][experiment.RULES[3]]


def test_independent_program_agrees():
    i, r = read(RESULTS / 'independent_check.json'), read(RESULTS / 'exam_peachtree_report.json')
    assert i['same_as_exam'] == i['exam_directions'] == r['units'] and i['truth_count'] == r['truth_count']
    for k in ('found', 'missed', 'mean_abs_s', 'within_2s'):
        assert i['green_start'][k] == r['green_start'][k]
    for mine, theirs in (('按周期算', '按周期算'), ('满 15 辆才说', '满 N 辆才说')):
        a, b = i['redraw_wrong_share'][mine], r['methods'][theirs]
        assert a['lowest'] <= b['wrong_share'] <= a['highest'] and abs(a['mean_spoke_share'] - b['spoke_share']) < 0.005


def test_sealed_score_is_reproduced():
    s = score_sealed.score(score_sealed.load(RESULTS / 'exam_questions.jsonl'), score_sealed.load(score_sealed.KEY))
    assert json.loads(json.dumps(s)) == read(RESULTS / 'exam_questions_score.json')


def answer(action='answer', tool='check_junction', junction='P10', period='P-1245', direction=None, say=''):
    return dict(action=action, tool=tool, junction=junction, period=period, direction=direction, say=say)


def key(calls=(), ask=False, missing=(), decline=False, also=()):
    return {'calls': [dict(zip(('tool', 'junction', 'period', 'direction'), c)) for c in calls], 'ask_back': ask,
            'missing': list(missing), 'decline': decline, 'also_accept': list(also)}


def test_sealed_scoring_by_hand():
    J, one = score_sealed.judge, ('lookup', '10', '12:45', None)
    assert J(answer(direction='NB'), key([one])) == 'right'                                    # 查路口不比方向
    assert J(answer(period='P-1600'), key([one])) == 'wrong'
    why = key([('explain', '10', '12:45', 'NB')])
    assert J(answer(tool='explain_reason', direction='NB'), why) == 'right'
    assert J(answer(tool='explain_reason', direction='SB'), why) == 'wrong'
    two = key([one, ('report', '14', '16:00', None)])
    assert J(answer(), two) == 'half' and J(answer(junction='P12'), two) == 'wrong'
    both = key([one], decline=True)
    assert J(answer(), both) == 'half' and J(answer('decline', None, None, None), both) == 'half'
    ask = key(ask=True, missing=['junction', 'period'])
    assert J(answer('ask', say='请问是哪个路口、哪个时段？'), ask) == 'right'
    assert J(answer('ask', say='请问是哪个时段？'), ask) == 'wrong' and J(answer(), ask) == 'wrong'
    no = key(decline=True, also=['ask_back'])
    assert J(answer('ask', say='请问是哪个时段？'), no) == 'right' and J(answer(), no) == 'wrong'
    assert J(answer('ask', say='请问是哪个时段？'), key(decline=True)) == 'wrong'
    assert score_sealed.elsewhere(answer(junction='P14'), key([one])) and not score_sealed.elsewhere(answer(), key([one]))


# 句子是另写的，不是封存题的原话
@pytest.mark.parametrize('q,action,junction,tool', [
    ('芝加哥 12 街中午堵不堵', 'decline', None, None),
    ('10 街中午，说错了，是 12 街', 'answer', 'P12', 'check_junction'),
    ('10 街和 12 街中午都看看', 'ask', None, None),
    ('14 街中午和下午都要', 'ask', None, None),
    ('12 街下午停车时间有多久', 'answer', 'P12', 'check_junction'),
    ('10 街附近哪能停车', 'decline', None, None),
    ('11 街中午往南怎么这么慢', 'answer', 'P11', 'explain_reason'),
    ('12 街 16:00 到 16:15 出体检单', 'answer', 'P12', 'write_checkup'),
])
def test_rules_added_after_the_exam(q, action, junction, tool):
    r = route.by_rules(q)
    assert (r['action'], r['junction'] if action == 'answer' else None, r['tool'] if action == 'answer' else None) == (action, junction, tool)


def test_program_stops_what_the_model_missed():
    raw = {'intent': 'check', 'junction': 'P10', 'period': 'P-1600', 'direction': 'none'}
    assert route.checked('10 街明天下午四点会堵吗', raw)['action'] == 'decline'
    assert route.checked('伦敦 10 街下午四点堵吗', raw)['action'] == 'decline'
    assert route.checked('10 街和 14 街下午四点看一下', raw)['action'] == 'ask'
    assert route.checked('10 街下午四点看一下', raw)['action'] == 'answer'


def test_frozen_line_is_still_what_was_tested():
    assert (C.ALPHA, C.LEAST_CARS, C.PASS_LINE) == (0.02, 15, 0.05)
