"""把车分到周期里，得出每一轮的证据；再用全部车辆得出标准答案。"""
import math

import numpy as np
import pandas as pd

from . import config as C


def cycles_of(sig, period):
    """一个时段里的完整周期：上一段绿灯结束（红灯开始）到这一段绿灯结束。

    红灯开始前就要有录像，绿灯要在时段内结束；缺头缺尾的不算。
    """
    s = sig.sort_values('green').reset_index(drop=True)
    out = pd.DataFrame({'red': s.yellow_end.shift(1), 'green': s.green, 'end': s.end, 'yellow_end': s.yellow_end})
    # 录像开头已经在排队的车没有被记录，所以整个红灯都要在录像里
    ok = (out.red >= 0) & (out.end >= period['start']) & (out.end < period['end'])
    return out[ok].reset_index(drop=True)


def evidence(cars, cyc):
    """一组车（同一方向、同一转向）对每个周期给出什么证据。

    返回每辆车每个相关周期一行：
      fail  停下排队，绿灯放完还没过去
      late  停过，在绿灯最后 15 秒里才过去
      free  几乎不减速，在绿灯结束前至少 15 秒就过去
      pass  其余过去了的
    """
    rows = []
    red, end, yel = cyc.red.values, cyc.end.values, cyc.yellow_end.values
    green = cyc.green.values
    for c in cars.itertuples(index=False):
        if np.isnan(c.cross):
            continue
        for k in range(len(cyc)):
            limit = yel[k] + C.AFTER_YELLOW
            if c.cross > limit:
                # 停下的时刻要在绿灯结束前 10 秒以前，过线在黄灯结束之后
                if not np.isnan(c.stop1) and c.stop1 < end[k] - C.JOIN_BEFORE_END:
                    rows.append((c.car, k, 'fail', c.cross - end[k]))
                continue
            if c.cross > red[k] + C.AFTER_YELLOW:
                margin = end[k] - c.cross
                if margin < C.SLACK and not np.isnan(c.stop1):
                    kind = 'late'
                elif margin >= C.SLACK and c.vmin >= C.FREE_SPEED and c.cross >= green[k]:
                    kind = 'free'
                else:
                    kind = 'pass'
                rows.append((c.car, k, kind, -margin))
            break
    return pd.DataFrame(rows, columns=['car', 'cycle', 'kind', 'after_end'])


def truth_cycles(cars, cyc):
    """用全部车辆给每一轮下结论：fail 没放完，slack 有富余，tight 刚好。"""
    ev = evidence(cars, cyc)
    stopped = set(cars.car[cars.stop1.notna()])
    out = []
    for k, c in cyc.iterrows():
        e = ev[ev.cycle == k]
        left = int((e.kind == 'fail').sum())
        served = e[e.kind != 'fail']
        queued = served[served.car.isin(stopped)]
        spare = -queued.after_end.max() if len(queued) else c.end - c.green
        kind = 'fail' if left else ('slack' if spare >= C.SLACK else 'tight')
        out.append({'cycle': k, 'red': c.red, 'green': c.green, 'end': c.end, 'green_s': round(c.end - c.green, 1),
                    'served': len(served), 'left': left, 'spare_s': round(float(spare), 1), 'kind': kind})
    return pd.DataFrame(out, columns=['cycle', 'red', 'green', 'end', 'green_s', 'served', 'left', 'spare_s', 'kind'])


def need(k):
    """K 个周期里至少要几个才够得上「不够」和「有空」。"""
    return math.ceil(k * C.SHORT_SHARE - 1e-9), math.ceil(k * C.SPARE_SHARE - 1e-9)


def verdict(kinds):
    """整个时段的标准答案。"""
    k = len(kinds)
    f, s = sum(x == 'fail' for x in kinds), sum(x == 'slack' for x in kinds)
    nf, ns = need(k)
    if f >= nf:
        return 'short'
    if s >= ns and f <= C.SPARE_MAX_FAIL:
        return 'spare'
    return 'unsure'


def build_units(p, sig, city, visible):
    """每个「时段 + 路口 + 方向 + 直行或左转」一个单元，带周期、车、标准答案。"""
    units = []
    info = C.CITIES[city]
    for pn, (pid, per) in enumerate(info['periods'].items()):
        part = pn if city == 'peachtree' else 0
        for jid in info['junctions']:
            for direction in ('NB', 'SB', 'EB', 'WB'):
                for move in ('T', 'L'):
                    u = {'id': f'{pid}|{jid}|{direction}|{move}', 'period': pid, 'junction': jid,
                         'direction': direction, 'move': move}
                    if visible.get(f'{jid}|{direction}', 0) < C.MIN_VISIBLE_FT:
                        units.append({**u, 'status': 'blind'})
                        continue
                    s = sig[(sig.junction == jid) & (sig.part == part) & (sig.direction == direction)
                            & (sig.move == move)]
                    cars = p[(p.junction == jid) & (p.direction == direction) & (p.move == move)]
                    if city == 'peachtree':
                        cars = cars[cars.period == pid]
                    cyc = cycles_of(s, per)
                    if len(cyc) < 3:
                        units.append({**u, 'status': 'no_signal'})
                        continue
                    lo, hi = cyc.red.min() - 1, cyc.yellow_end.max() + 400
                    cars = cars[(cars.cross > lo) & (cars.cross < hi)].reset_index(drop=True)
                    ev = evidence(cars, cyc)
                    cars = cars[cars.car.isin(set(ev.car))].reset_index(drop=True)
                    if len(cars) < C.MIN_CARS_ALL:
                        units.append({**u, 'status': 'too_quiet', 'n_cars': len(cars)})
                        continue
                    t = truth_cycles(cars, cyc)
                    units.append({**u, 'status': 'ok', 'n_cars': len(cars), 'cyc': cyc, 'cars': cars, 'ev': ev,
                                  'cycles': t, 'K': len(t), 'truth': verdict(list(t.kind)),
                                  'F': int((t.kind == 'fail').sum()), 'S': int((t.kind == 'slack').sum())})
    return units
