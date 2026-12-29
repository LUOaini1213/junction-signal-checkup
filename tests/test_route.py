import pytest

import exam
from checkup import route

CASES = [
    ('第11街下午四点往北直行绿灯够不够', ('check_junction', 'P11', 'P-1600', 'NB', 'answer')),
    ('14街中午由北向南为什么说绿灯不够', ('explain_reason', 'P14', 'P-1245', 'SB', 'answer')),
    ('给环球影城路 8:50 出一张体检单', ('write_checkup', 'L2', 'L-0845', None, 'answer')),
    ('主街早上八点半哪个方向最该看', ('check_junction', 'L3', 'L-0828', None, 'answer')),
    ('十二街四点一刻南进口绿灯够吗', ('check_junction', 'P12', 'P-1600', 'NB', 'answer')),
    ('绿灯够不够啊', ('check_junction', None, None, None, 'ask')),
    ('第十街北向绿灯够吗', ('check_junction', 'P10', None, 'NB', 'ask')),
    ('中午哪个方向最堵', ('check_junction', None, 'P-1245', None, 'ask')),
    ('第13街中午绿灯够吗', (None, None, None, None, 'decline')),
    ('第10街晚上九点绿灯够吗', (None, None, None, None, 'decline')),
    ('第10街早上八点半绿灯够吗', (None, None, None, None, 'decline')),
    ('11街中午加五秒能省多少时间', (None, None, None, None, 'decline')),
    ('帮我把12街下午的绿灯改长一点', (None, None, None, None, 'decline')),
    ('10th街晚高峰哪边最该看', ('check_junction', 'P10', 'P-1600', None, 'answer')),
    ('12th St 12点50从南往北给我来一张体检单', ('write_checkup', 'P12', 'P-1245', 'NB', 'answer')),
    ('把第14街下午四点的左转和直行对调一下', (None, None, None, None, 'decline')),
    ('第11街下午两点绿灯够吗', (None, None, None, None, 'decline')),
]


@pytest.mark.parametrize('q,want', CASES)
def test_rules(q, want):
    r = route.by_rules(q)
    assert r['action'] == want[4]
    if want[4] != 'decline':
        assert (r['tool'], r['junction'], r['period'], r['direction']) == want[:4]


def fake(**k):
    base = {'intent': 'check', 'junction': 'none', 'period': 'none', 'direction': 'none', **k}
    return lambda prompt, schema: base


def test_model_cannot_invent_a_junction_or_time():
    plain, checked, _ = route.by_model('绿灯够不够啊', fake(junction='P10', period='P-1245'))
    assert plain['action'] == 'answer' and checked['action'] == 'ask'


def test_model_cannot_invent_just_one_of_them():
    r = route.by_model('中午绿灯够不够', fake(junction='P10', period='P-1245'))[1]
    assert r['action'] == 'ask' and r['junction'] is None and '哪个路口' in r['say']
    r = route.by_model('第10街绿灯够不够', fake(junction='P10', period='P-1245'))[1]
    assert r['action'] == 'ask' and r['period'] is None and '哪个时段' in r['say']


def test_english_direction_word_is_not_a_street_name():
    r = route.by_model('下午四点 northbound 绿灯够不够', fake(junction='P14', period='P-1600', direction='NB'))[1]
    assert r['action'] == 'ask' and r['junction'] is None and r['direction'] == 'NB'


def test_words_in_the_question_win_over_the_model():
    _, c, _ = route.by_model('第11街中午往南绿灯够吗', fake(junction='P12', period='P-1600', direction='NB'))
    assert (c['junction'], c['period'], c['direction']) == ('P11', 'P-1245', 'SB')


def test_model_decides_what_is_wanted():
    assert route.by_model('第11街中午绿灯够吗', fake(intent='other', junction='P11', period='P-1245'))[1]['action'] == 'decline'


def test_question_is_last_in_the_prompt():
    seen = []
    route.by_model('第11街中午绿灯够吗', lambda p, s: seen.append(p) or fake()(p, s))
    assert seen[0].startswith(route.PROMPT) and seen[0].rstrip().endswith('第11街中午绿灯够吗')


def test_scoring_accepts_other_spellings():
    g = exam.tidy({'tool': '查路口', 'junction': '14th', 'period': '16:00-16:15', 'direction': '北向', 'action': 'answer'})
    assert g == {'tool': 'check_junction', 'junction': 'P14', 'period': 'P-1600', 'direction': 'NB', 'action': 'answer'}
    g = exam.tidy({'tool': 'write_checkup', 'junction': '10', 'period': '中午', 'direction': '', 'action': '回答'})
    assert (g['junction'], g['period'], g['direction'], g['action']) == ('P10', 'P-1245', None, 'answer')


def test_noon_is_not_afternoon():
    assert route.find_period('noon', 'peachtree') == 'P-1245' and route.find_period('afternoon', 'peachtree') == 'P-1600'


def test_scoring():
    gold = {'tool': 'check_junction', 'junction': 'P10', 'period': 'P-1245', 'direction': None, 'action': 'answer'}
    assert exam.same({**gold, 'direction': 'NB'}, gold)                       # 标准答案没写方向就不查方向
    assert not exam.same(gold, {**gold, 'direction': 'NB'})
    assert not exam.same({**gold, 'tool': 'explain_reason'}, gold)
    assert exam.same({**gold, 'action': 'ask'}, {**gold, 'action': 'ask', 'junction': None})
    assert not exam.same({**gold, 'action': 'ask'}, gold)
