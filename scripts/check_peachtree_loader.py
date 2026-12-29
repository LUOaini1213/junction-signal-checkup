"""只检查亚特兰大的文件读得对不对：时段能不能分开、变灯记录和车流的钟对不对得上。

不算、也不打印任何方向的结论。冻结之前只允许跑这一个。
"""
import numpy as np

from common import PEACH_CSV, PEACH_SIG, RESULTS, save
from checkup import config as C
from checkup import load, signals

d = load.read_tracks(PEACH_CSV, 'peachtree')
p = load.passes(d, 'peachtree')
sig, notes = signals.peachtree(PEACH_SIG, p)
out = {'cars': int(d.car.nunique()), 'passes': len(p), 'green_rows': len(sig),
       'visible_ft': load.visible_length(d, 'peachtree'), 'left_turn_uses': notes}
best = []
for shift in range(-20, 21):
    bad = n = 0
    for part, pid in enumerate(C.CITIES['peachtree']['periods']):
        for (j, w), s in sig[(sig.part == part) & (sig.move == 'T')].groupby(['junction', 'direction']):
            x = p[(p.period == pid) & (p.junction == j) & (p.direction == w) & (p.move == 'T')].cross.dropna().values
            x = x[(x > 0) & (x < 900)]
            if len(x):
                bad += signals.share_in_red(x + shift, s) * len(x)
                n += len(x)
    best.append((round(bad / n, 4), shift))
out['best_clock_shift_s'] = min(best)[1]
out['share_crossing_in_red'] = {'no_shift': dict((s, b) for b, s in best)[0], 'best': min(best)[0]}
save(RESULTS / 'peachtree_loader_check.json', out)
print(out)
