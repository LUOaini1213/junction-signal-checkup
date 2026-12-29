import pytest

import exam
from checkup import llm, tools, words

CARDS = [c for c in tools.all_cards() if 'K' in c]


def find(verdict, share=None):
    return next(c for c in CARDS if c['verdict'] == verdict and c['n_cars'] > 0 and share in (None, c['share']))


def test_every_template_passes_its_own_check():
    assert CARDS
    for c in CARDS:
        assert words.check(words.template(c), c) == [], c['id']


def test_twenty_wrong_numbers_are_all_blocked():
    r = exam.tamper(tools.all_cards(), n=20, seed=11)
    assert r['blocked'] == 20 and r['right_texts_wrongly_blocked'] == 0
    assert exam.tamper(tools.all_cards(), n=300, seed=12)['blocked'] == 300


@pytest.mark.parametrize('change', [
    lambda t, c: t.replace(f"一共 {c['K']} 个周期", f"一共 {c['m_fail']} 个周期").replace(
        f"有 {c['m_fail']} 个周期有车", f"有 {c['K']} 个周期有车"),                       # 两个数对调
    lambda t, c: t + '预计能省下不少时间。',
    lambda t, c: t.replace('绿灯不够', '绿灯有空'),
    lambda t, c: t + '不过也可以说绿灯有空。',
    lambda t, c: t.replace('南向左转', '北向左转'),
    lambda t, c: t.replace('左转', '直行'),
    lambda t, c: t.replace(f"{c['m_fail']} 个周期有车", '四个周期有车'),
    lambda t, c: t + '大约百分之三十的车受影响。',
    lambda t, c: t.replace('08:45', '08:15'),
    lambda t, c: t.replace(f"{c['n_cars']} 辆", f"{c['n_cars']}0 辆"),
    lambda t, c: '',
])
def test_specific_lies_are_blocked(change):
    c = find('short')
    good = words.template(c)
    bad = change(good, c)
    assert bad != good and words.check(bad, c)


def test_no_advice_to_add_green_without_evidence():
    c = find('few')
    assert words.check(words.template(c) + '可考虑加几秒。', c)


def test_place_is_added_when_missing():
    c = find('short')
    t = '结论：绿灯不够。'
    assert words.with_place(c, t).startswith('环球影城路路口南向左转，08:45 到 09:00。') and words.check(words.with_place(c, t), c) == []
    assert words.with_place(c, words.template(c)) == words.template(c)


def test_model_text_is_replaced_when_wrong():
    c = find('short')
    ok = words.template(c)
    assert llm.explain(c, lambda p, s: {'text': ok}) == (ok, 'model', [])
    text, who, bad = llm.explain(c, lambda p, s: {'text': ok.replace(str(c['n_cars']), '999')})
    assert who == 'template' and text == ok and bad

    def broken(p, s):
        raise ValueError
    assert llm.explain(c, broken)[1] == 'template'
