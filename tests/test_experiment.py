import pandas as pd

from checkup import experiment as X


def rows(*r):
    return pd.DataFrame(r, columns=['rate', 'draw', 'unit', 'truth', 'K', 'n_cars', 'n', 'm_fail', 'm_slack', 'mean_wait'])


def test_longest_wait_is_scored_per_junction():
    d = rows((0.1, 0, 'p|A|NB|T', 'short', 9, 9, 9, 0, 0, 50.0), (0.1, 0, 'p|A|SB|T', 'spare', 9, 9, 9, 0, 0, 10.0),
             (0.1, 0, 'p|B|NB|T', 'short', 9, 9, 9, 0, 0, 10.0), (0.1, 0, 'p|B|SB|T', 'spare', 9, 9, 9, 0, 0, 50.0),
             (0.1, 0, 'p|C|NB|T', 'short', 9, 0, 0, 0, 0, float('nan')))
    a = X.tally_longest(d)['all']
    assert (a['n'], a['right'], a['wrong'], a['silent']) == (3, 1, 1, 1) and a['wrong_share'] == 0.5


def test_tally_counts_each_kind_of_mistake():
    d = X.say_all(rows((0.1, 0, 'a', 'short', 9, 40, 9, 3, 0, 1.0), (0.1, 1, 'a', 'unsure', 9, 40, 9, 3, 0, 1.0),
                       (0.1, 2, 'a', 'spare', 9, 40, 9, 0, 8, 1.0), (0.1, 3, 'a', 'unsure', 9, 40, 9, 0, 9, 1.0),
                       (0.1, 4, 'a', 'short', 9, 2, 2, 2, 0, 1.0)))
    t = X.tally(d, X.RULES[0])
    assert (t['right'], t['wrong'], t['silent']) == (2, 2, 1)
    assert (t['said_short'], t['wrong_short'], t['said_spare'], t['wrong_spare'], t['few']) == (2, 1, 2, 1, 1)
    assert t['wrong_share'] == 0.5


def test_range_moves_whole_directions():
    # 一个方向全错、九个方向全对：按方向重抽，范围要很宽；当成 100 份独立证据就会窄得不对
    d = X.say_all(rows(*[(0.1, i, f'u{u}', 'unsure' if u == 0 else 'short', 9, 40, 9, 3, 0, 1.0) for u in range(10) for i in range(10)]))
    lo, hi = X.spread(d, X.RULES[0])
    assert lo == 0 and hi >= 0.25
