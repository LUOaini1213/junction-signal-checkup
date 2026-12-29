"""变灯时刻。统一成一张表：路口、方向、直行或左转、绿灯开始、绿灯结束、黄灯结束（单位：秒）。"""
import re

import numpy as np
import pandas as pd

from . import config as C

# 洛杉矶四个路口的黄灯和全红秒数，抄自各路口配时表第 2 页（文件包里的 int087 到 int090.pdf）
YELLOW = {87: {2: 3.9, 6: 3.9, 4: 3.5},
          88: {1: 3.0, 2: 3.9, 3: 3.5, 4: 3.5, 5: 3.0, 6: 3.9},
          89: {2: 3.5, 6: 3.5, 5: 3.0},
          90: {2: 3.5, 6: 3.5, 5: 3.0}}
ALLRED = {87: {2: 0.5, 6: 0.5, 4: 0.5},
          88: {1: 1.0, 2: 1.5, 3: 2.4, 4: 2.4, 5: 1.0, 6: 1.5},
          89: {2: 1.0, 6: 1.0, 5: 0.5},
          90: {2: 1.0, 6: 1.0, 5: 0.5}}
# 哪个方向归哪一段绿灯管，抄自配时表第 1 页的箭头图。左转没有专用箭头的，跟同方向直行走
PHASE = {87: {('SB', 'T'): 2, ('NB', 'T'): 6},
         88: {('NB', 'T'): 2, ('SB', 'T'): 6, ('SB', 'L'): 1, ('NB', 'L'): 5},
         89: {('SB', 'T'): 2, ('NB', 'T'): 6, ('SB', 'L'): 2, ('NB', 'L'): 6},
         90: {('SB', 'T'): 2, ('NB', 'T'): 6, ('SB', 'L'): 2, ('NB', 'L'): 6}}
# 左转专用绿灯排在同一组直行之前：1 在 2 前面，5 在 6 前面
BEFORE = {1: 2, 5: 6}


def read_split_report(path):
    """洛杉矶「每轮各方向绿灯几秒」报告。每行一轮：时刻、周期长、八个绿灯秒数。"""
    rows = []
    with open(path, encoding='ascii', errors='replace') as f:
        for line in f:
            m = re.match(r'^(\d\d):(\d\d):(\d\d)\s+\d+\s+(\d+)\s+(\d+)((?:\s+\d+){8})\s*$', line)
            if m:
                h, mi, s = (int(x) for x in m.group(1, 2, 3))
                g = [int(x) for x in m.group(6).split()]
                rows.append([h * 3600 + mi * 60 + s - (8 * 3600 + 28 * 60), int(m.group(4))] + g)
    if not rows:
        raise ValueError(f'没有读到任何一轮：{path}')
    a = pd.DataFrame(rows, columns=['stamp', 'cycle'] + [f'g{k}' for k in range(1, 9)])
    return a[(a.stamp > -400) & (a.stamp < 2300)].reset_index(drop=True)


def lay_out(report, node, shift):
    """把报告里的秒数接成时刻。假设直行绿灯在「报告时刻 + shift」结束。"""
    out = []
    for (direction, move), ph in PHASE[node].items():
        for r in report.itertuples():
            end = r.stamp + shift
            if ph in BEFORE:                      # 左转专用：在直行绿灯开始之前结束
                through = BEFORE[ph]
                end = end - getattr(r, f'g{through}') - YELLOW[node][ph] - ALLRED[node][ph]
            green = getattr(r, f'g{ph}')
            if green > 0:
                out.append((direction, move, end - green, end, end + YELLOW[node][ph]))
    return pd.DataFrame(out, columns=['direction', 'move', 'green', 'end', 'yellow_end'])


def share_in_red(cross, sig):
    """过线时刻落在红灯里的比例。"""
    if len(cross) == 0:
        return np.nan
    s = sig.sort_values('green')
    k = np.searchsorted(s.green.values, cross, side='right') - 1
    ok = (k >= 0) & (cross <= s.yellow_end.values[np.clip(k, 0, None)] + C.AFTER_YELLOW)
    return float(1 - ok.mean())


def fit_shift(report, node, p):
    """唯一不知道的一个数：整体早几秒还是晚几秒。逐秒试，让红灯里过线的车最少。"""
    best = []
    for shift in np.arange(-50.0, 50.5, 0.5):
        sig = lay_out(report, node, shift)
        bad = n = 0
        for (direction, move), s in sig.groupby(['direction', 'move']):
            x = p[(p.direction == direction) & (p.move == move)].cross.dropna().values
            if len(x):
                bad += share_in_red(x, s) * len(x)
                n += len(x)
        best.append((bad / n, shift))
    low = min(b for b, _ in best)
    near = [s for b, s in best if b <= low + 1e-9]
    return float(np.median(near)), float(low)


def merge_green(sig, gap=1.0):
    """两段绿灯之间没有红灯（相隔不到 gap 秒）就接成一段。"""
    out = []
    for g, e, y in sig.sort_values('green')[['green', 'end', 'yellow_end']].itertuples(index=False):
        if out and g - out[-1][2] <= gap:
            out[-1][1], out[-1][2] = max(out[-1][1], e), max(out[-1][2], y)
        else:
            out.append([g, e, y])
    return pd.DataFrame(out, columns=['green', 'end', 'yellow_end'])


def lankershim(report_dir, p):
    rows, fits = [], {}
    for jid, j in C.CITIES['lankershim']['junctions'].items():
        node = j['report']
        rep = read_split_report(report_dir / f'RSM{node:03d}-061605.txt')
        shift, bad = fit_shift(rep, node, p[p.junction == jid])
        fits[jid] = {'shift_s': shift, 'share_crossing_in_red': round(bad, 4)}
        for (direction, move), s in lay_out(rep, node, shift).groupby(['direction', 'move']):
            m = merge_green(s)
            m.insert(0, 'move', move)
            m.insert(0, 'direction', direction)
            m.insert(0, 'junction', jid)
            rows.append(m)
    sig = pd.concat(rows, ignore_index=True)
    sig.insert(1, 'part', 0)
    return sig.round(1), fits


def read_change_log(path):
    """亚特兰大官方变灯记录。单位 0.1 秒，三列一组：绿灯、黄灯、红灯开始。缺头缺尾的行丢掉。"""
    d = pd.read_csv(path, sep='\t', dtype=str, encoding='ascii')
    d.columns = [c.strip() for c in d.columns]
    out = {}
    for name, move in (('Left', 'L'), ('Thru', 'T')):
        cols = [f'{x}_{name}' for x in ('BG', 'BY', 'BR')]
        if not set(cols) <= set(d.columns):
            continue
        q = d[cols].apply(lambda s: pd.to_numeric(s.str.strip(), errors='coerce')).dropna() / 10.0
        q.columns = ['green', 'end', 'yellow_end']
        if not ((q.green < q.end) & (q.end <= q.yellow_end)).all():
            raise ValueError(f'变灯先后不对：{path}')
        out[move] = q.reset_index(drop=True)
    if 'T' not in out:
        raise ValueError(f'没有直行绿灯：{path}')
    return out


def left_may_use_through(cross, own, through, need=0.2):
    """左转车有两成以上在直行绿灯里（专用绿灯以外）过线，就算直行绿灯时也能左转。"""
    if len(cross) == 0:
        return False
    in_own = np.array([((own.green <= t) & (t <= own.yellow_end + C.AFTER_YELLOW)).any() for t in cross])
    in_thr = np.array([((through.green <= t) & (t <= through.yellow_end + C.AFTER_YELLOW)).any() for t in cross])
    return bool((in_thr & ~in_own).mean() >= need)


def peachtree(log_dir, p):
    rows, notes = [], {}
    for part, per in enumerate(C.CITIES['peachtree']['periods'].values()):
        pid = list(C.CITIES['peachtree']['periods'])[part]
        for jid, j in C.CITIES['peachtree']['junctions'].items():
            for direction in ('NB', 'SB', 'EB', 'WB'):
                log = read_change_log(log_dir / f"Peachtree_{j['report']}_{direction}_{per['file']}.txt")
                thr = log['T']
                left, how = thr, '跟直行绿灯走'
                if 'L' in log:
                    x = p[(p.junction == jid) & (p.direction == direction) & (p.move == 'L')
                          & (p.period == pid)].cross.dropna().values
                    if left_may_use_through(x, log['L'], thr):
                        left, how = pd.concat([log['L'], thr]), '专用绿灯加直行绿灯'
                    else:
                        left, how = log['L'], '只用专用绿灯'
                notes[f'{pid}|{jid}|{direction}'] = how
                for move, s in (('T', thr), ('L', left)):
                    m = merge_green(s, gap=10.0 if move == 'L' else 1.0)
                    m.insert(0, 'move', move)
                    m.insert(0, 'direction', direction)
                    m.insert(0, 'part', part)
                    m.insert(0, 'junction', jid)
                    rows.append(m)
    return pd.concat(rows, ignore_index=True).round(1), notes
