"""仓库里存的结果，是不是真的由现在的代码和小表算出来的；说明和网页里的数是不是同一份。"""
import json
import re

import pandas as pd
import pytest

import update_readme
from checkup import cards, cycles, experiment, sample
from checkup import config as C
from common import DERIVED, RESULTS, ROOT, read


@pytest.fixture(scope='module')
def units():
    p = pd.read_csv(DERIVED / 'lankershim_passes.csv')
    s = pd.read_csv(DERIVED / 'lankershim_signals.csv')
    return cycles.build_units(p, s, 'lankershim', read(DERIVED / 'lankershim_meta.json')['visible_ft'])


def test_truth_is_reproduced(units):
    assert json.loads(json.dumps(experiment.describe(units))) == read(RESULTS / 'lankershim_units.json')


def test_cards_are_reproduced(units):
    assert json.loads(json.dumps(cards.build(units))) == read(RESULTS / 'cards_lankershim.json')


def test_first_draws_are_reproduced(units):
    a = sample.draw_table(units, draws=3)
    b = pd.read_csv(RESULTS / 'lankershim_draws.csv')
    b = b[b.draw < 3].reset_index(drop=True)
    cols = ['rate', 'draw', 'unit', 'truth', 'K', 'n_cars', 'n', 'm_fail', 'm_slack']
    pd.testing.assert_frame_equal(a[cols].reset_index(drop=True), b[cols], check_dtype=False)


def test_summary_matches_draws():
    d = experiment.say_all(pd.read_csv(RESULTS / 'lankershim_draws.csv'))
    s = read(RESULTS / 'lankershim_sampling.json')
    for r in experiment.RULES[:3]:
        assert experiment.tally(d, r) == s[r]['all']
    assert experiment.tally_longest(d)['all'] == s[experiment.RULES[3]]['all']


def test_rule_in_use_is_the_rule_that_was_chosen():
    r = read(RESULTS / 'choose_rule.json')
    assert r['final_alpha'] == C.ALPHA and r['final_least'] == C.LEAST_CARS
    for h in '甲乙':
        t = r['table'][f'{h}|a={C.ALPHA}']
        assert t['wrong_share'] <= C.PASS_LINE and t['worst_case'] <= C.PASS_LINE


def test_design_page_numbers():
    t = (ROOT / 'docs' / 'design.md').read_text(encoding='utf-8')
    assert f'a = {C.ALPHA}；对照办法 N = {C.LEAST_CARS}' in t


def test_readme_numbers_come_from_results():
    assert (ROOT / 'README.md').read_text(encoding='utf-8') == update_readme.render()


def test_page_is_one_file_and_matches_results():
    t = (ROOT / 'index.html').read_text(encoding='utf-8')
    assert not re.search(r'<(script|link|img|iframe)[^>]+(src|href)=', t) and 'fetch(' not in t and '@import' not in t
    d = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', t, re.S).group(1))
    lk = d['cities'][0]
    mine = {(c['id'], c['share']): c for c in lk['cards']}
    for c in read(RESULTS / 'cards_lankershim.json'):
        got = {k: v for k, v in mine[(c['id'], c['share'])].items() if k != 'text'}
        assert got == c
    a = read(RESULTS / 'lankershim_sampling.json')['按周期算']['all']
    assert lk['methods']['rows'][0]['right'] == f"{a['right']:,}"
    for w in ('采纳', '退回', '拿不准'):
        assert w in t
    json.dumps(d['qa'])


def test_no_raw_tracks_in_repo():
    for f in (ROOT / 'data' / 'derived').iterdir():
        assert f.stat().st_size < 1_000_000
    assert 'data/raw/' in (ROOT / '.gitignore').read_text(encoding='utf-8')
