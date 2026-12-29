"""只看抽到的车，能不能开口。"""
from math import comb

import numpy as np

from . import config as C
from .cycles import need


def lucky(k, bad, n, m):
    """袋子里 k 个球，其中 bad 个是黑的。不放回摸 n 个，摸到至少 m 个黑球的概率。"""
    if m <= 0:
        return 1.0
    total = comb(k, n)
    return sum(comb(bad, x) * comb(k - bad, n - x) for x in range(m, min(bad, n) + 1)) / total


def lucky_miss(k, m):
    """假如其实有 2 个周期没放完：m 个「看起来有富余」的周期碰巧全都避开了它们的概率。"""
    return comb(k - 2, m) / comb(k, m)


def cycle_table(ev, cars=None):
    """抽到的车覆盖了哪些周期，每个周期是哪种证据。ev 是 cycles.evidence 的结果。"""
    if cars is not None:
        ev = ev[ev.car.isin(cars)]
    out = {}
    for k, kind in zip(ev.cycle, ev.kind):
        out.setdefault(int(k), set()).add(kind)
    res = {}
    for k, kinds in out.items():
        if 'fail' in kinds:
            res[k] = 'fail'
        elif 'free' in kinds and 'late' not in kinds:
            res[k] = 'slack'
        else:
            res[k] = 'seen'
    return res


def chance_short(k, n, m_fail):
    """真实情况差一个周期才够得上「不够」时，碰巧看到这么多的概率。"""
    return lucky(k, need(k)[0] - 1, n, m_fail)


def chance_spare(k, n, m_slack):
    """「有空」有两个条件，所以算两个概率，取大的：有富余的周期差一个才够；或者其实有两个周期没放完。"""
    return max(lucky(k, need(k)[1] - 1, n, m_slack), lucky_miss(k, m_slack))


def decide(k, n, m_fail, m_slack, alpha=None):
    """K 个周期，抽到的车覆盖 n 个，其中 m_fail 个肯定没放完，m_slack 个看起来有富余。"""
    a = C.ALPHA if alpha is None else alpha
    p_short = chance_short(k, n, m_fail)
    p_spare = chance_spare(k, n, m_slack) if m_fail == 0 else 1.0
    if p_short <= a:
        v = 'short'
    elif p_spare <= a:
        v = 'spare'
    elif chance_spare(k, n, n) > a:
        v = 'few'                       # 没看到车的周期太多：就算看到的每一轮都有富余，也还不敢说有空
    else:
        v = 'unsure'
    return {'verdict': v, 'p_short': p_short, 'p_spare': p_spare}


def fewest_cycles(k, alpha=None):
    """一共 K 个周期，至少要看到几个周期、证据全都一样，才开得了口。返回（说不够，说有空）。"""
    a = C.ALPHA if alpha is None else alpha
    f = next(n for n in range(1, k + 1) if chance_short(k, n, n) <= a)
    s = next(n for n in range(1, k + 1) if chance_spare(k, n, n) <= a)
    return f, s


def judge(unit, sampled=None, alpha=None):
    """对一个单元下判断。sampled 是抽到的车号集合，None 表示全部车辆都看得到。"""
    ev = unit['ev'] if sampled is None else unit['ev'][unit['ev'].car.isin(sampled)]
    t = cycle_table(ev)
    kinds = list(t.values())
    r = decide(unit['K'], len(t), kinds.count('fail'), kinds.count('slack'), alpha)
    r.update(K=unit['K'], n=len(t), m_fail=kinds.count('fail'), m_slack=kinds.count('slack'),
             n_cars=int(ev.car.nunique()), cycles=t)
    return r


# ---- 对照办法 ----

def always(n, m_fail, m_slack):
    """不管车多少都给建议：哪种证据多说哪种；一样多就按没放完说；一辆车都没有才不说。"""
    if n == 0:
        return 'few'
    return 'short' if m_fail >= m_slack and m_fail > 0 else 'spare'


def by_count(k, n, m_fail, m_slack, n_cars, least):
    """满 least 辆才说，说的时候按看到的比例，用和标准答案一样的三分之一、三分之二。"""
    if n_cars < least or n == 0:
        return 'few'
    if m_fail / n >= C.SHORT_SHARE:
        return 'short'
    if m_slack / n >= C.SPARE_SHARE and m_fail <= C.SPARE_MAX_FAIL:
        return 'spare'
    return 'unsure'


def longest_wait(mean_wait):
    """谁停得最久就给谁。mean_wait：{单元: 平均停车秒数}，返回单元名或 None。"""
    x = {u: w for u, w in mean_wait.items() if w is not None and not np.isnan(w)}
    return max(x, key=x.get) if x and max(x.values()) > 0 else None
