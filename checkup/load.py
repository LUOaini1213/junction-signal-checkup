"""把 NGSIM 轨迹读成一张小表：每辆车在每个路口前走一次，记一行。

两座城市的文件是同一种格式，用同一段代码读。
"""
import numpy as np
import pandas as pd

from . import config as C

DIRCODE = {'EB': 1, 'NB': 2, 'WB': 3, 'SB': 4}      # NGSIM 的编号
USE = ['Vehicle_ID', 'Frame_ID', 'Global_Time', 'Local_Y', 'v_Vel', 'Lane_ID',
       'Int_ID', 'Section_ID', 'Direction', 'Movement']
TYPES = {'Vehicle_ID': 'i4', 'Frame_ID': 'i4', 'Global_Time': 'i8', 'Local_Y': 'f4', 'v_Vel': 'f4',
         'Lane_ID': 'i4', 'Int_ID': 'i1', 'Section_ID': 'i1', 'Direction': 'i1', 'Movement': 'i1'}
LANK_T0 = 1118935680000      # 2005-06-16 08:28:00（洛杉矶夏令时），毫秒


def read_tracks(path, city):
    """读轨迹。返回的 t 是秒；洛杉矶从 08:28 起算，亚特兰大从各自时段开头起算。"""
    d = pd.read_csv(path, usecols=USE, dtype=TYPES)
    base = d.Global_Time - 100 * d.Frame_ID
    if city == 'lankershim':
        # 两段文件首尾相接：后一段只收 08:45 以后新出现的车，合起来就是连续的 32 分钟
        d['part'] = (base != base.min()).astype('i1')
        d['t'] = (d.Global_Time - LANK_T0) / 1000.0
    else:
        code = {p['base']: k for k, p in enumerate(C.CITIES[city]['periods'].values())}
        d['part'] = base.map(code)
        if d.part.isna().any():
            raise ValueError('Global_Time 减 100×Frame_ID 出现了没见过的时段')
        d['part'] = d.part.astype('i1')
        d['t'] = d.Frame_ID / 10.0
    d['car'] = d.part.astype('i4') * 100000 + d.Vehicle_ID
    return d.drop(columns=['Global_Time', 'Frame_ID', 'Vehicle_ID']).sort_values(['car', 't'], ignore_index=True)


def passes(d, city):
    """每辆车每次进路口一行：什么时候出现、第一次停下、停多久、什么时候过停车线、直行还是左转。"""
    d = d.copy()
    d['prev_int'] = d.groupby('car').Int_ID.shift(1).fillna(0)
    out = []
    for jid, j in C.CITIES[city]['junctions'].items():
        enter = d[(d.Int_ID == j['int_id']) & (d.prev_int == 0)]
        enter = enter.groupby('car').agg(cross=('t', 'first'), move=('Movement', 'first'))
        for direction, sec in j['section'].items():
            q = d[(d.Section_ID == sec) & (d.Direction == DIRCODE[direction])]
            if q.empty:
                continue
            g = q.groupby('car')
            r = g.agg(part=('part', 'first'), seen=('t', 'min'), left=('t', 'max'),
                      y_in=('Local_Y', 'first'), y_out=('Local_Y', 'last'),
                      vmin=('v_Vel', 'min'), lane=('Lane_ID', 'last'))
            s = q[q.v_Vel < C.STOP_SPEED].groupby('car').agg(stop1=('t', 'min'), stopped=('t', 'size'),
                                                             moved=('t', 'max'), y_stop=('Local_Y', 'last'))
            s['stopped'] = s.stopped / 10.0
            r = r.join(s).join(enter)
            # 同一辆车可能绕回来：只认在离开这段路之后 10 秒内的过线
            r.loc[(r.cross < r.seen) | (r.cross > r.left + 10), ['cross', 'move']] = np.nan
            r['stopped'] = r.stopped.fillna(0.0)
            r['junction'], r['direction'] = jid, direction
            out.append(r.reset_index())
    p = pd.concat(out, ignore_index=True)
    p['move'] = p.move.map({1: 'T', 2: 'L', 3: 'R'})
    p['period'] = [_period(city, a, b, c) for a, b, c in zip(p.part, p.cross, p.left)]
    cols = ['junction', 'direction', 'period', 'car', 'move', 'lane', 'seen', 'stop1', 'moved', 'stopped',
            'cross', 'vmin', 'y_in', 'y_out', 'y_stop']
    p = p[cols].sort_values(['junction', 'direction', 'cross', 'car'], ignore_index=True)
    return p.round({'seen': 1, 'stop1': 1, 'moved': 1, 'stopped': 1, 'cross': 1, 'vmin': 1,
                    'y_in': 0, 'y_out': 0, 'y_stop': 0})


def _period(city, part, cross, left):
    names = list(C.CITIES[city]['periods'])
    if city == 'peachtree':
        return names[int(part)]
    t = left if np.isnan(cross) else cross
    return names[0] if t < C.CITIES[city]['periods'][names[0]]['end'] else names[1]


def visible_length(d, city):
    """每个方向停车线前能看到多长（英尺）：路段里最远和最近的位置之差。"""
    out = {}
    for jid, j in C.CITIES[city]['junctions'].items():
        for direction, sec in j['section'].items():
            q = d[(d.Section_ID == sec) & (d.Direction == DIRCODE[direction])]
            out[f'{jid}|{direction}'] = round(float(q.Local_Y.max() - q.Local_Y.min()), 0) if len(q) else 0.0
    return out
